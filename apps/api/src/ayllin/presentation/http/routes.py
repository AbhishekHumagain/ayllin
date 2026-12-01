from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from ayllin.bootstrap import build_services
from ayllin.infrastructure.auth import (
    COOKIE,
    MAX_AGE,
    credentials_valid,
    new_session,
    valid_session,
)
from ayllin.presentation.http.schemas import (
    AccessTokenConnection,
    DiscordSettings,
    Login,
    SpeechText,
    Status,
    VoiceAnswer,
    VoiceQuestion,
)

services = build_services()
router = APIRouter()
security = HTTPBasic(auto_error=False)


def authenticated(request, credentials):
    return valid_session(request.cookies.get(COOKIE)) or (
        credentials is not None and credentials_valid(credentials.username, credentials.password)
    )


def authenticate(request: Request, credentials: Optional[HTTPBasicCredentials] = Depends(security)):
    if not authenticated(request, credentials):
        raise HTTPException(401, "Please sign in at /login")


def same_origin(request):
    # JSON requests plus same-origin checks prevent cross-site login/logout.
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Cross-origin request rejected")


@router.post("/api/login")
def login(body: Login, request: Request):
    same_origin(request)
    client = request.client.host if request.client else "local"
    if not request.app.state.login_limiter.allowed(client):
        raise HTTPException(429, "Too many sign-in attempts. Wait one minute.")
    if not credentials_valid(body.username, body.password):
        raise HTTPException(401, "Incorrect username or password. Try again.")
    response = JSONResponse({"ok": True})
    response.set_cookie(
        COOKIE,
        new_session(),
        max_age=MAX_AGE,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
    )
    return response


@router.post("/api/logout")
def logout(request: Request):
    same_origin(request)
    response = JSONResponse({"ok": True})
    response.delete_cookie(COOKIE, httponly=True, samesite="strict")
    return response


@router.get("/healthz")
def health():
    return services.accounts.health()


@router.get("/api/status", response_model=Status, dependencies=[Depends(authenticate)])
def status():
    return services.accounts.runtime_status()


@router.get("/api/imports", dependencies=[Depends(authenticate)])
def imports():
    return services.imports.overview()


@router.post("/api/connections/canvas", dependencies=[Depends(authenticate)])
def connect_canvas(body: AccessTokenConnection, request: Request):
    same_origin(request)
    return services.accounts.connect("canvas", body.token)


@router.post("/api/connections/{provider}/sync", dependencies=[Depends(authenticate)])
def request_sync(provider: str, request: Request):
    same_origin(request)
    return services.accounts.sync(provider)


@router.post("/api/connections/linkedin", dependencies=[Depends(authenticate)])
def connect_linkedin(body: AccessTokenConnection, request: Request):
    same_origin(request)
    return services.accounts.connect("linkedin", body.token)


@router.get("/api/job-emails", dependencies=[Depends(authenticate)])
def job_emails():
    return services.jobs.list_jobs()


@router.get("/api/notifications", dependencies=[Depends(authenticate)])
def notification_status():
    return services.notifications.status()


@router.post("/api/notifications/discord", dependencies=[Depends(authenticate)])
def configure_discord(body: DiscordSettings, request: Request):
    same_origin(request)
    return services.accounts.configure_discord(body.webhook_url, body.enabled)


@router.post("/api/notifications/discord/disable", dependencies=[Depends(authenticate)])
def disable_discord(request: Request):
    same_origin(request)
    return services.accounts.disable_discord()


@router.post("/api/notifications/discord/test", dependencies=[Depends(authenticate)])
def test_discord(request: Request):
    same_origin(request)
    return services.accounts.test_discord()


@router.get("/api/dashboard", dependencies=[Depends(authenticate)])
def dashboard_data():
    return services.dashboard.build_dashboard()


@router.get("/api/resumes/{index}", dependencies=[Depends(authenticate)])
def resume_document(index: int):
    path = services.accounts.resume(index)
    return FileResponse(path, media_type="application/pdf", content_disposition_type="inline")


@router.post("/api/voice/query", response_model=VoiceAnswer, dependencies=[Depends(authenticate)])
def voice_query(body: VoiceQuestion, request: Request):
    same_origin(request)
    return services.voice.reply(body.query, body.language)


@router.post("/api/voice/speech", dependencies=[Depends(authenticate)])
def local_speech(body: SpeechText, request: Request):
    same_origin(request)
    return Response(
        services.speech.synthesize(body.text),
        media_type="audio/wav",
        headers={"X-Ayllin-Voice": "ryan-local"},
    )
