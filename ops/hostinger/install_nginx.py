"""Add only Ayllin's virtual host to the existing file-mounted Nginx configuration."""

import argparse
import subprocess
from datetime import datetime, timezone
from pathlib import Path

HOST = "api.ayllin.abhishekhumagain.com.np"
CONFIG = Path("/opt/vital30/deploy/nginx/prod-ssl.conf")
CONTAINER = "vital30-nginx-1"
BACKUP_DIR = Path("/opt/ayllin/backups")


def configuration(stage):
    if stage == "http":
        return f"""
# BEGIN AYLLIN HTTP
server {{
    listen 80;
    server_name {HOST};
    location ^~ /.well-known/acme-challenge/ {{
        root /etc/letsencrypt/ayllin-webroot;
        try_files $uri =404;
    }}
    location / {{ return 301 https://$host$request_uri; }}
}}
# END AYLLIN HTTP
"""
    return f"""
# BEGIN AYLLIN HTTPS
server {{
    listen 443 ssl;
    server_name {HOST};
    ssl_certificate /etc/letsencrypt/live/{HOST}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/{HOST}/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    client_max_body_size 32k;
    resolver 127.0.0.11 valid=10s ipv6=off;
    set $ayllin_upstream http://ayllin-api:8000;
    location /api/ {{
        proxy_pass $ayllin_upstream;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Connection "";
        proxy_http_version 1.1;
        proxy_read_timeout 90s;
        proxy_cache off;
    }}
    location = /healthz {{
        proxy_pass $ayllin_upstream;
        proxy_set_header Host $host;
        proxy_cache off;
    }}
    location / {{ return 404; }}
}}
# END AYLLIN HTTPS
"""


def nginx(*arguments):
    subprocess.run(["docker", "exec", CONTAINER, "nginx", *arguments], check=True)


def install(stage):
    original = CONFIG.read_text()
    marker = f"# BEGIN AYLLIN {stage.upper()}"
    if marker in original:
        print("Ayllin block already exists; configuration left unchanged.")
        return
    if stage == "https" and not Path(f"/etc/letsencrypt/live/{HOST}/fullchain.pem").is_file():
        raise ValueError("Obtain the API domain certificate before installing HTTPS.")
    nginx("-t")
    backup_dir = BACKUP_DIR
    backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    backup = backup_dir / (
        "nginx-prod-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f") + ".conf"
    )
    backup.write_text(original)
    backup.chmod(0o600)
    try:
        # Preserve the inode: this file is bind-mounted into an already running container.
        with CONFIG.open("a") as stream:
            stream.write(configuration(stage))
        nginx("-t")
        nginx("-s", "reload")
    except BaseException:
        with CONFIG.open("w") as stream:
            stream.write(original)
        raise
    print("Ayllin virtual host added; existing Nginx containers and routes retained.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["http", "https"])
    install(parser.parse_args().stage)
