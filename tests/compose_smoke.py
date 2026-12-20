"""Run a single-use Compose project. Never send fixtures to a running user instance."""

import json
import os
import secrets
import socket
import subprocess
from http.client import HTTPConnection
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "samples" / "632626200206202105220204001011302001.png"


def request(port, path, token=None, *, expected=200, body=None, content_type=None, method=None):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if content_type:
        headers["Content-Type"] = content_type
    conn = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request(method or ("POST" if body else "GET"), path, body=body, headers=headers)
        with conn.getresponse() as response:
            if response.status != expected:
                raise AssertionError(f"{path} expected {expected}, got {response.status}")
            return response.read()
    finally:
        conn.close()


def verify(port, token, viewer_token, *, initial):
    if json.loads(request(port, "/api/health"))["status"] != "ok":
        raise AssertionError("Unhealthy application")
    request(port, "/api/config", expected=401)
    request(port, "/api/reference", expected=401)
    if json.loads(request(port, "/api/config", viewer_token))["role"] != "viewer":
        raise AssertionError("Viewer role was not loaded")
    request(port, "/api/audit", viewer_token, expected=403)
    if json.loads(request(port, "/api/reference", viewer_token))["totals"] != {"catalog": 801, "loss": 24}:
        raise AssertionError("Reference snapshots are missing or incomplete")
    if json.loads(request(port, "/api/config", token))["demo"] is not False:
        raise AssertionError("Unexpected demo mode")
    if b"MSHD" not in request(port, "/") or b"centers" not in request(port, "/static/atlas.json"):
        raise AssertionError("Missing web assets")
    for asset in ("js/main.js", "style.css", "leaflet/leaflet.js"):
        if request(port, f"/static/{asset}") != (ROOT / "web" / asset).read_bytes():
            raise AssertionError(f"Unexpected web asset: {asset}")
    total = json.loads(request(port, "/api/reports", token))["summary"]["total"]
    if total != 0:
        raise AssertionError(f"Unexpected record count {total}")
    if initial:
        boundary = secrets.token_hex(20)
        body = (
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="mode"\r\n\r\nmedia\r\n'
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{FIXTURE.name}"\r\n'
                "Content-Type: image/png\r\n\r\n"
            ).encode()
            + FIXTURE.read_bytes()
            + f"\r\n--{boundary}--\r\n".encode()
        )
        content_type = f"multipart/form-data; boundary={boundary}"
        request(port, "/api/import", expected=401, body=body, content_type=content_type)
        request(port, "/api/import", viewer_token, expected=403, body=body, content_type=content_type)
        reply = request(
            port, "/api/import", token, expected=201, body=body, content_type=content_type
        )
        if json.loads(reply)["inserted"] != 1:
            raise AssertionError("Fixture import failed")
        request(port, f"/api/reports/{FIXTURE.stem}", token, method="DELETE")
    report = json.loads(request(port, f"/api/reports/{FIXTURE.stem}/history", viewer_token))
    if report["current"]["id"] != FIXTURE.stem or report["current"]["status"] != "archived":
        raise AssertionError("Archived record missing")
    if report["version"] != 2 or report["history"][0]["reason"] != "archive":
        raise AssertionError("Archive history missing")
    if request(port, f"/api/files/{FIXTURE.stem}?status=archived", token) != FIXTURE.read_bytes():
        raise AssertionError("Attachment bytes changed")
    if not request(port, "/api/export?format=xlsx&status=archived", viewer_token).startswith(b"PK"):
        raise AssertionError("Viewer Excel export did not return an XLSX")


def main():
    with (ROOT / "data" / "regions.db").open("rb") as source:
        if source.read(16) != b"SQLite format 3\x00":
            raise RuntimeError("Fetch data/regions.db with git lfs pull before starting")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    token = secrets.token_urlsafe(32)
    viewer_token = secrets.token_urlsafe(32)
    project = "mshd-check-" + secrets.token_hex(6)
    env = dict(os.environ, MSHD_TOKEN=token, MSHD_VIEWER_TOKEN=viewer_token, MSHD_HTTP_PORT=str(port))

    def compose(*args):
        subprocess.run(
            ["docker", "compose", "-p", project, "-f", "compose.yaml", *args],
            cwd=ROOT,
            env=env,
            check=True,
        )

    print(f"Isolated test project {project}", flush=True)
    compose("config", "--quiet")
    compose("build")
    try:
        compose("up", "-d", "--wait", "--wait-timeout", "90")
        compose("ps")
        verify(port, token, viewer_token, initial=True)
        print("PASS health, admin/viewer, Excel export, local map, import, archive and original attachment")
        compose("restart", "app")
        compose("up", "-d", "--wait", "--wait-timeout", "90")
        verify(port, token, viewer_token, initial=False)
        print("PASS restart and archive history and attachment comparison")
        compose("up", "-d", "--force-recreate", "--wait", "--wait-timeout", "90")
        verify(port, token, viewer_token, initial=False)
        print("PASS fresh container with persisted archive history and identical attachment")
    finally:
        compose("down")


if __name__ == "__main__":
    main()
