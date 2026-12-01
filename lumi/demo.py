"""One-command local supervisor; stops both processes on exit or child failure."""
import os
import signal
import subprocess
import sys
import time
from .config import data_dir, password
from .store import initialize


def main():
    os.umask(0o077)
    initialize()
    password()
    print('Lumi demo: http://127.0.0.1:8000 | username: lumi', flush=True)
    print('Password is stored locally in: ' + str(data_dir() / 'dashboard-password') + ' (unless LUMI_PASSWORD is set)', flush=True)
    children = []
    def shutdown(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, shutdown)
    try:
        children.append(subprocess.Popen([sys.executable, '-m', 'lumi.worker']))
        children.append(subprocess.Popen([sys.executable, '-m', 'uvicorn', 'lumi.api:app', '--host', '127.0.0.1', '--port', '8000']))
        while all(child.poll() is None for child in children):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=8)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == '__main__':
    main()
