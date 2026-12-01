import json
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional, Literal
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field
from .config import password
from .auth import COOKIE, MAX_AGE, credentials_valid, new_session, valid_session
from .store import connect, initialize
from .integrations.sync import overview


@asynccontextmanager
async def lifespan(app):
    initialize()
    password()
    yield


app = FastAPI(title="Lumi", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
security = HTTPBasic(auto_error=False)


def authenticated(request, credentials):
    return (valid_session(request.cookies.get(COOKIE)) or
            (credentials is not None and credentials_valid(credentials.username, credentials.password)))


def authenticate(request: Request, credentials: Optional[HTTPBasicCredentials] = Depends(security)):
    if not authenticated(request, credentials):
        raise HTTPException(401, "Please sign in at /login")


class Login(BaseModel):
    username: str = Field(max_length=128)
    password: str = Field(max_length=1024)


@app.get('/login')
def login_page():
    return FileResponse(Path(__file__).parent / 'static' / 'login.html')


def same_origin(request):
    # JSON requests plus same-origin checks prevent cross-site login/logout.
    origin = request.headers.get('origin')
    if origin and origin != str(request.base_url).rstrip('/'):
        raise HTTPException(403, "Cross-origin request rejected")


@app.post('/api/login')
def login(body: Login, request: Request):
    same_origin(request)
    if not credentials_valid(body.username, body.password):
        raise HTTPException(401, "Incorrect username or password. Try again.")
    response = JSONResponse({"ok": True})
    response.set_cookie(COOKIE, new_session(), max_age=MAX_AGE, httponly=True,
                        secure=request.url.scheme == 'https', samesite='strict')
    return response


@app.post('/api/logout')
def logout(request: Request):
    same_origin(request)
    response = JSONResponse({"ok": True})
    response.delete_cookie(COOKIE, httponly=True, samesite='strict')
    return response


class Priority(BaseModel):
    title: str
    source: str
    reason: str


class Task(BaseModel):
    id: str
    kind: str
    state: str
    scheduled_at: float
    started_at: Optional[float]
    finished_at: Optional[float]
    attempts: int
    result: Optional[dict]
    error: Optional[str]


class Status(BaseModel):
    name: str = "Lumi"
    mode: str = "demo"
    generated_at: float
    worker_heartbeat: Optional[float]
    worker_healthy: bool
    priorities: List[Priority]
    tasks: List[Task]
    integrations: dict


@app.middleware('http')
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'"
    return response


@app.get('/healthz')
def health():
    with connect() as db:
        db.execute('SELECT 1').fetchone()
    return {"status": "ok", "service": "lumi-web"}


@app.get('/api/status', response_model=Status, dependencies=[Depends(authenticate)])
def status():
    with connect() as db:
        tasks = []
        for row in db.execute('SELECT * FROM tasks ORDER BY scheduled_at DESC LIMIT 30'):
            task = dict(row)
            task['result'] = json.loads(task['result']) if task['result'] else None
            tasks.append(task)
        latest = db.execute("SELECT result FROM tasks WHERE state='succeeded' ORDER BY finished_at DESC LIMIT 1").fetchone()
        heartbeat = db.execute('SELECT heartbeat FROM worker_health WHERE id=1').fetchone()
    now = time.time()
    beat = heartbeat['heartbeat'] if heartbeat else None
    sources = overview()['sources']
    return Status(mode='dry_run' if any(s['state'] != 'not_connected' for s in sources) else 'demo', generated_at=now, worker_heartbeat=beat, worker_healthy=beat is not None and now - beat < 10,
                  priorities=json.loads(latest['result'])['priorities'] if latest else [], tasks=tasks,
                  integrations={source['provider'].title(): source['state'].replace('_', ' ') for source in sources})


@app.get('/')
def dashboard(request: Request, credentials: Optional[HTTPBasicCredentials] = Depends(security)):
    if not authenticated(request, credentials):
        return RedirectResponse('/login', status_code=303)
    return FileResponse(Path(__file__).parent / 'static' / 'index.html')


@app.get('/assets/{name}')
def asset(name: str):
    if name not in ('app.js', 'style.css', 'login.js', 'connections.js', 'jobs.js', 'dashboard.css'):
        raise HTTPException(404)
    return FileResponse(Path(__file__).parent / 'static' / name)


@app.get('/connections')
def connections_page(request: Request, credentials: Optional[HTTPBasicCredentials] = Depends(security)):
    if not authenticated(request, credentials):
        return RedirectResponse('/login', status_code=303)
    return FileResponse(Path(__file__).parent / 'static' / 'connections.html')


@app.get('/api/imports', dependencies=[Depends(authenticate)])
def imports():
    from .integrations.sync import overview
    return overview()


class AccessTokenConnection(BaseModel):
    token: str = Field(min_length=1, max_length=4096, pattern=r'^\S+$')


@app.post('/api/connections/canvas', dependencies=[Depends(authenticate)])
def connect_canvas(body: AccessTokenConnection, request: Request):
    same_origin(request)
    from .integrations.credentials import save, CANVAS_ORIGIN
    from .integrations.connect import mark_connected
    save('canvas', {'origin': CANVAS_ORIGIN, 'token': body.token.strip()})
    mark_connected('canvas')
    return {'ok': True, 'message': 'Saved locally. Waiting for the worker to verify access and import.'}


@app.post('/api/connections/{provider}/sync', dependencies=[Depends(authenticate)])
def request_sync(provider: str, request: Request):
    same_origin(request)
    from .integrations.credentials import PROVIDERS
    if provider not in PROVIDERS:
        raise HTTPException(404)
    with connect() as db:
        source = db.execute('SELECT state FROM integrations WHERE provider=?', (provider,)).fetchone()
        if not source or source['state'] == 'needs_reauth':
            raise HTTPException(409, 'Connect or reauthorize this account first.')
        db.execute('UPDATE integrations SET next_sync=0 WHERE provider=?', (provider,))
    return {'ok': True}


@app.post('/api/connections/linkedin', dependencies=[Depends(authenticate)])
def connect_linkedin(body: AccessTokenConnection, request: Request):
    same_origin(request)
    from .integrations.credentials import save
    from .integrations.connect import mark_connected
    save('linkedin', {'token': body.token})
    mark_connected('linkedin')
    return {'ok': True, 'message': 'Token saved locally. The worker will verify basic profile access. Jobs, messages, and connections are outside this API scope.'}


@app.get('/job-emails')
def job_emails_page(request: Request, credentials: Optional[HTTPBasicCredentials] = Depends(security)):
    if not authenticated(request, credentials):
        return RedirectResponse('/login', status_code=303)
    return FileResponse(Path(__file__).parent / 'static' / 'jobs.html')


@app.get('/api/job-emails', dependencies=[Depends(authenticate)])
def job_emails():
    from .jobs import list_jobs
    return list_jobs()


class DiscordSettings(BaseModel):
    webhook_url: str = Field(min_length=1, max_length=512)
    enabled: bool = True


@app.get('/api/notifications', dependencies=[Depends(authenticate)])
def notification_status():
    from .notifications import status
    return status()


@app.post('/api/notifications/discord', dependencies=[Depends(authenticate)])
def configure_discord(body: DiscordSettings, request: Request):
    same_origin(request)
    from .notifications import validate_webhook
    from .integrations.credentials import save
    try:
        url = validate_webhook(body.webhook_url)
    except ValueError as exc:
        raise HTTPException(422,str(exc))
    save('discord', {'webhook_url':url,'enabled':body.enabled})
    return {'ok':True,'message':'Saved. New vacancy alerts will go to your designated Discord channel. No historical alerts or test message sent.'}


@app.post('/api/notifications/discord/disable', dependencies=[Depends(authenticate)])
def disable_discord(request: Request):
    same_origin(request)
    from .integrations.credentials import load, save
    config = load('discord') or {}
    save('discord',dict(config,enabled=False))
    with connect() as db:
        db.execute("UPDATE notifications SET discord_state='disabled' WHERE discord_state='pending'")
    return {'ok':True}


@app.post('/api/notifications/discord/test', dependencies=[Depends(authenticate)])
def test_discord(request: Request):
    same_origin(request)
    from .integrations.credentials import load
    import uuid
    config=load('discord') or {}
    if not config.get('enabled'):
        raise HTTPException(409,'Save and enable your Discord webhook first.')
    with connect() as db:
        if db.execute("SELECT 1 FROM notifications WHERE new_count=0 AND created_at>?",(time.time()-60,)).fetchone():
            raise HTTPException(429,'Wait one minute before sending another test.')
        db.execute("INSERT INTO notifications(id,created_at,new_count,discord_state) VALUES (?,?,0,'pending')",(str(uuid.uuid4()),time.time()))
    return {'ok':True,'message':'One test alert queued for your designated Discord channel.'}


@app.get('/api/dashboard', dependencies=[Depends(authenticate)])
def dashboard_data():
    from .dashboard import build_dashboard
    return build_dashboard()


@app.get('/api/resumes/{index}', dependencies=[Depends(authenticate)])
def resume_document(index: int):
    from .config import data_dir
    config = data_dir() / 'job-profile.json'
    documents = json.loads(config.read_text()).get('sources',[]) if config.exists() else []
    if index < 0 or index >= len(documents):
        raise HTTPException(404,'Resume not found')
    path = Path(documents[index])
    if not path.is_file() or path.suffix.lower() != '.pdf':
        raise HTTPException(404,'Resume PDF unavailable')
    return FileResponse(path,media_type='application/pdf',filename=path.name,content_disposition_type='inline')


class VoiceQuestion(BaseModel):
    language: Literal['en-US','ne-NP'] = 'en-US'
    query: str = Field(min_length=1, max_length=300, pattern=r'.*\S.*')


class VoiceAnswer(BaseModel):
    language: Literal['en-US','ne-NP'] = 'en-US'
    topic: str
    answer: str
    generated_at: Optional[float] = None
    read_only: bool = True


@app.post('/api/voice/query', response_model=VoiceAnswer, dependencies=[Depends(authenticate)])
def voice_query(body: VoiceQuestion, request: Request):
    same_origin(request)
    from .voice import reply
    return reply(body.query, body.language)


class SpeechText(BaseModel):
    text: str = Field(min_length=1, max_length=1500, pattern=r'.*\S.*')


@app.post('/api/voice/speech', dependencies=[Depends(authenticate)])
def local_speech(body: SpeechText, request: Request):
    same_origin(request)
    from .speech import synthesize
    from fastapi.responses import Response
    try:
        audio = synthesize(body.text)
    except BlockingIOError:
        raise HTTPException(429,'Local voice is busy. Try again shortly.')
    except (FileNotFoundError, ImportError):
        raise HTTPException(503,'Install the local male voice engine/model on the Lumi server first.')
    except Exception:
        raise HTTPException(503,'Local speech generation failed. Text replies remain available.')
    return Response(audio,media_type='audio/wav',headers={'Cache-Control':'no-store','X-Lumi-Voice':'ryan-local'})
