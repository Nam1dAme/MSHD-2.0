"""Exercise real Waitress restarts without Docker or an existing user database."""

import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from compose_smoke import ROOT, request, verify


def run_once(db, token, viewer_token, initial):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = dict(
        os.environ,
        MSHD_HOST="127.0.0.1",
        MSHD_PORT=str(port),
        MSHD_DB=str(db),
        MSHD_TOKEN=token,
        MSHD_VIEWER_TOKEN=viewer_token,
        MSHD_REGIONS_DB=str(ROOT / "data" / "regions.db"),
    )
    flags = ["-S"] if sys.flags.no_site else []
    process = subprocess.Popen([sys.executable, "-B", *flags, "-m", "mshd"], cwd=ROOT, env=env)
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Waitress exited early ({process.returncode})")
            try:
                request(port, "/api/health")
                break
            except ConnectionRefusedError:
                time.sleep(0.1)
        else:
            raise TimeoutError("Waitress failed to start")
        if not db.is_file() or process.poll() is not None:
            raise RuntimeError("The isolated database or process is missing")
        verify(port, token, viewer_token, initial=initial)
    finally:
        process.terminate()
        process.wait(timeout=10)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="mshd-native-") as tmp:
        token = secrets.token_urlsafe(32)
        viewer_token = secrets.token_urlsafe(32)
        for attempt in range(3):
            run_once(Path(tmp) / "reports.db", token, viewer_token, initial=attempt == 0)
            print(
                f"PASS native process {attempt + 1}/3, auth, Excel, archive history and attachment",
                flush=True,
            )
