import json
import time
import pytest
from fastapi.testclient import TestClient
from lumi.api import app
from lumi.store import connect, initialize, enqueue
from lumi.worker import tick


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv('LUMI_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('LUMI_PASSWORD', 'test-only-password')
    monkeypatch.setenv('LUMI_MODE', 'demo')
    initialize()


def test_scheduled_execution_persists_and_does_not_duplicate():
    now = time.time()
    task_id = tick(now)
    initialize()  # restart initialization must preserve history and schedule
    assert tick(now + 1) is None
    with connect() as db:
        task = db.execute('SELECT * FROM tasks WHERE id=?', (task_id,)).fetchone()
        assert task['state'] == 'succeeded'
        assert len(json.loads(task['result'])['priorities']) == 3
        assert db.execute('SELECT count(*) FROM tasks').fetchone()[0] == 1
        assert db.execute('SELECT count(*) FROM audit').fetchone()[0] == 3


def test_expired_demo_execution_recovers():
    now = time.time()
    with connect() as db:
        db.execute('UPDATE schedules SET next_run=?', (now + 1000,))
        task_id = enqueue(db, now - 60)
        db.execute("UPDATE tasks SET state='running', attempts=1,lease_until=? WHERE id=?", (now - 1, task_id))
    assert tick(now) == task_id
    with connect() as db:
        task = db.execute('SELECT * FROM tasks WHERE id=?', (task_id,)).fetchone()
        assert task['attempts'] == 2
        assert task['state'] == 'succeeded'


def test_recovery_attempts_are_bounded():
    now = time.time()
    with connect() as db:
        db.execute('UPDATE schedules SET next_run=?', (now + 1000,))
        task_id = enqueue(db, now)
        db.execute("UPDATE tasks SET state='running',attempts=3,lease_until=? WHERE id=?", (now - 1, task_id))
    assert tick(now) is None
    with connect() as db:
        assert db.execute('SELECT state FROM tasks WHERE id=?', (task_id,)).fetchone()[0] == 'failed'


def test_dashboard_authentication_and_persisted_result():
    tick()
    with TestClient(app) as client:
        assert client.get('/', follow_redirects=False).headers['location'] == '/login'
        assert client.get('/api/status').status_code == 401
        assert client.get('/api/status', auth=('lumi', 'wrong')).status_code == 401
        response = client.get('/api/status', auth=('lumi', 'test-only-password'))
        assert response.status_code == 200
        assert response.json()['tasks'][0]['state'] == 'succeeded'
        assert response.json()['worker_healthy'] is True
        assert response.headers['cache-control'] == 'no-store'
        assert client.get('/', auth=('lumi', 'test-only-password')).status_code == 200


def test_live_mode_fails_closed(monkeypatch):
    monkeypatch.setenv('LUMI_MODE', 'live')
    with pytest.raises(RuntimeError):
        initialize()


def test_backup_restore(tmp_path):
    from scripts.database import copy_database
    tick()
    backup = tmp_path / 'backup.db'
    restored = tmp_path / 'restored.db'
    copy_database(tmp_path / 'lumi.db', backup)
    copy_database(backup, restored)
    import sqlite3
    with sqlite3.connect(str(restored)) as db:
        assert db.execute("SELECT count(*) FROM tasks WHERE state='succeeded'").fetchone()[0] == 1
    with pytest.raises(ValueError):
        copy_database(backup, restored)


def test_generated_password_persists_with_private_permissions(monkeypatch, tmp_path):
    from lumi.config import password
    monkeypatch.delenv('LUMI_PASSWORD')
    first = password()
    assert len(first) >= 24
    assert password() == first
    assert (tmp_path / 'dashboard-password').stat().st_mode & 0o777 == 0o600


def test_form_login_cookie_and_logout():
    with TestClient(app) as client:
        assert client.get('/login').status_code == 200
        assert client.get('/assets/login.js').status_code == 200
        assert client.post('/api/login', json={'username': 'lumi', 'password': 'bad'}).status_code == 401
        assert client.get('/api/status').status_code == 401
        response = client.post('/api/login', json={'username': 'lumi', 'password': 'test-only-password'})
        assert response.status_code == 200
        assert 'HttpOnly' in response.headers['set-cookie']
        assert 'SameSite=strict' in response.headers['set-cookie']
        assert client.get('/').status_code == 200
        assert client.get('/api/status').status_code == 200
        assert client.post('/api/logout').status_code == 200
        assert client.get('/api/status').status_code == 401


def test_session_tampering_expiry_and_password_change(monkeypatch):
    from lumi.auth import new_session, valid_session, MAX_AGE
    issued = time.time()
    monkeypatch.setattr('lumi.auth.time.time', lambda: issued)
    token = new_session()
    assert valid_session(token)
    assert not valid_session(token + 'x')
    monkeypatch.setattr('lumi.auth.time.time', lambda: issued + MAX_AGE + 1)
    assert not valid_session(token)
    monkeypatch.setattr('lumi.auth.time.time', lambda: issued)
    monkeypatch.setenv('LUMI_PASSWORD', 'changed-password')
    assert not valid_session(token)


def test_cross_origin_login_rejected():
    with TestClient(app) as client:
        response = client.post('/api/login', headers={'Origin': 'https://other.example'},
                               json={'username': 'lumi', 'password': 'test-only-password'})
        assert response.status_code == 403
        assert 'lumi_session' not in client.cookies
