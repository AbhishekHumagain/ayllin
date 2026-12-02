"""Production transport behavior and migration guards."""

import json
import os
import sqlite3
import subprocess
from pathlib import Path

import pytest
from ayllin.api import create_app
from ayllin.infrastructure.config import browser_origins
from fastapi.testclient import TestClient


def test_frontend_proxy_origin_is_explicit_and_cookies_are_secure(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-password")
    monkeypatch.setenv("AYLLIN_SECURE_COOKIES", "true")
    monkeypatch.setenv("AYLLIN_BROWSER_ORIGINS", "https://frontend.example")
    with TestClient(create_app(), base_url="https://api.example") as client:
        bad = client.post(
            "/api/login",
            headers={"Origin": "https://other.example"},
            json={"username": "ayllin", "password": "test-password"},
        )
        assert bad.status_code == 403
        response = client.post(
            "/api/login",
            headers={"Origin": "https://frontend.example"},
            json={"username": "ayllin", "password": "test-password"},
        )
        assert response.status_code == 200
        assert "Secure" in response.headers["set-cookie"].split("; ")
        assert (
            client.post(
                "/api/voice/query",
                headers={"Origin": "https://frontend.example"},
                json={"query": "status"},
            ).status_code
            == 200
        )
        assert (
            client.post("/api/logout", headers={"Origin": "https://other.example"}).status_code
            == 403
        )


@pytest.mark.parametrize(
    "origin",
    [
        "https://*.vercel.app",
        "https://user:secret@example.org",
        "http://example.org",
        "https://example.org/path",
    ],
)
def test_public_origin_configuration_rejects_ambiguous_or_insecure_origins(origin, monkeypatch):
    monkeypatch.setenv("AYLLIN_BROWSER_ORIGINS", origin)
    with pytest.raises(ValueError):
        browser_origins()


def test_vps_config_generator_is_private_and_refuses_overwrite(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location("configure", "ops/hostinger/configure.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.configure(tmp_path, "proxy_network", "ghcr.io/abhishekhumagain/ayllin:" + "a" * 40)
    path = tmp_path / ".env"
    before = path.read_bytes()
    assert path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        module.configure(tmp_path, "proxy_network", "ghcr.io/abhishekhumagain/ayllin:" + "b" * 40)
    assert path.read_bytes() == before


def test_restricted_ci_entry_rejects_shell_commands():
    result = subprocess.run(
        ["bash", "ops/hostinger/deploy-release.sh", "sh -c malicious"],
        env=dict(os.environ, SSH_ORIGINAL_COMMAND="sh -c malicious"),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "full commit SHA" in result.stderr


def test_vercel_does_not_rewrite_api_to_spa():
    config = json.loads(Path("apps/web/vercel.json").read_text())
    assert config["framework"] == "vite"
    assert config["rewrites"][0]["source"] == "/api/:path*"
    assert config["rewrites"][0]["destination"].endswith("/api/:path*")


def test_postgres_import_preserves_history_and_refuses_nonempty_target(tmp_path):
    if not os.environ.get("AYLLIN_TEST_POSTGRES_URL"):
        pytest.skip("Run with the dedicated PostgreSQL test service.")
    from ayllin.infrastructure.migrate_sqlite import migrate_snapshot
    from ayllin.infrastructure.store import connect

    source = tmp_path / "source.db"
    with sqlite3.connect(source) as db:
        for migration in sorted(
            Path("apps/api/src/ayllin/infrastructure/migrations").glob("*.sql")
        ):
            db.executescript(migration.read_text())
        db.execute(
            "INSERT INTO notifications(id,created_at,new_count,discord_state) VALUES ('n',1796142188.802191,1,'sending')"
        )
        db.execute("INSERT INTO audit(id,task_id,event,created_at) VALUES (100,'test','queued',1)")
    result = migrate_snapshot(source)
    assert result["notifications"] == 1
    with connect() as db:
        row = db.execute("SELECT * FROM notifications WHERE id='n'").fetchone()
        assert row["created_at"] == 1796142188.802191
        assert row["discord_state"] == "unknown"
        db.execute("INSERT INTO audit(task_id,event,created_at) VALUES ('next','queued',2)")
        assert db.execute("SELECT MAX(id) FROM audit").fetchone()[0] == 101
    with pytest.raises(ValueError, match="empty"):
        migrate_snapshot(source)
    with connect() as db:
        assert db.execute("SELECT count(*) FROM notifications").fetchone()[0] == 1


def test_nginx_validation_failure_restores_bind_mounted_file(tmp_path, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "nginx_installer", "ops/hostinger/install_nginx.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = tmp_path / "existing.conf"
    original = "server { listen 80; server_name existing.example; }\n"
    config.write_text(original)
    inode = config.stat().st_ino
    monkeypatch.setattr(module, "CONFIG", config)
    monkeypatch.setattr(module, "BACKUP_DIR", tmp_path / "backups")
    calls = []

    def validate(*args):
        calls.append(args)
        if len(calls) == 2:
            raise subprocess.CalledProcessError(1, "nginx -t")

    monkeypatch.setattr(module, "nginx", validate)
    with pytest.raises(subprocess.CalledProcessError):
        module.install("http")
    assert config.read_text() == original
    assert config.stat().st_ino == inode
    assert calls == [("-t",), ("-t",)]
    assert next((tmp_path / "backups").iterdir()).read_text() == original


@pytest.mark.parametrize("fail", [False, True])
def test_deploy_scope_and_image_rollback(tmp_path, fail):
    import shutil
    import sys

    if sys.platform != "linux":
        pytest.skip("Deployment shell targets the Ubuntu VPS; exercised in Linux CI.")
    script = tmp_path / "deploy.sh"
    shutil.copy("ops/hostinger/deploy.sh", script)
    previous = "ghcr.io/abhishekhumagain/ayllin:" + "a" * 40
    envfile = tmp_path / ".env"
    envfile.write_text("AYLLIN_IMAGE=" + previous + "\n")
    envfile.chmod(0o600)
    binary = tmp_path / "bin"
    binary.mkdir()
    docker = binary / "docker"
    docker.write_text("""#!/usr/bin/env python3
import json,os,sys
args=sys.argv[1:]
with open(os.environ['FAKE_LOG'],'a') as out:out.write(json.dumps({'args':args,'image':os.environ.get('AYLLIN_IMAGE')})+'\\n')
if 'pg_dump' in args:print('test backup bytes')
if os.environ.get('FAKE_FAIL')=='1' and 'up' in args and 'ayllin-api' in args and os.environ.get('AYLLIN_IMAGE','').endswith('b'*40):sys.exit(1)
""")
    docker.chmod(0o700)
    log = tmp_path / "commands.jsonl"
    env = dict(
        os.environ,
        PATH=str(binary) + ":" + os.environ["PATH"],
        FAKE_LOG=str(log),
        FAKE_FAIL="1" if fail else "0",
    )
    result = subprocess.run(
        ["bash", str(script), "b" * 40], env=env, capture_output=True, text=True
    )
    assert result.returncode == (5 if fail else 0), result.stderr
    commands = [json.loads(line) for line in log.read_text().splitlines()]
    for command in commands:
        assert command["args"][:3] == ["compose", "--project-name", "ayllin"]
        assert not set(command["args"]).intersection({"down", "prune", "stop", "restart"})
    assert list((tmp_path / "backups").glob("*.dump"))
    if fail:
        assert envfile.read_text() == "AYLLIN_IMAGE=" + previous + "\n"
        assert commands[-1]["image"] == previous
    else:
        assert envfile.read_text().strip().endswith("b" * 40)
