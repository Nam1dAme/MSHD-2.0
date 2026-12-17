"""Test a fresh unpacked Windows bundle and its backup round trip."""

from pathlib import Path
import sys
import subprocess
import time
import zipfile
import tempfile
import os
import json
import socket
import http.client


def main():
    root = Path(__file__).resolve().parents[1]
    out = root / "dist/MSHD-2.0.zip"
    (root / "tmp").mkdir(exist_ok=True)
    env = dict(os.environ)
    for k in list(env):
        if k.startswith("MSHD_") or k == "PYTHONPATH":
            env.pop(k)
    # 从新目录启动压缩包，隔离本机路径与已有业务数据。
    with tempfile.TemporaryDirectory(dir=root / "tmp") as folder:
        tmp = Path(folder)
        with zipfile.ZipFile(out) as archive:
            assert archive.testzip() is None
            archive.extractall(tmp)
        print("Archive CRC ok")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        env.update(MSHD_PORT=str(port), TEMP=folder, TMP=folder)

        def request(method, url, data=None):
            client = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                client.request(method, url, data, headers={"Content-Type": "application/json"})
                with client.getresponse() as r:
                    body = r.read()
                    assert 200 <= r.status < 300, (url, r.status, body[:200])
                    return body
            finally:
                client.close()

        def run(*args):
            subprocess.run([sys.executable, "-B", "-S", *args], cwd=tmp, env=env, check=True)

        # 依次验证空库写入、恢复后重启和独立演示模式。
        for args in ([], [], ["--demo"]):
            p = subprocess.Popen(
                [sys.executable, "-B", "-S", "-m", "mshd", *args], env=env, cwd=tmp
            )
            try:
                for _ in range(100):
                    assert p.poll() is None
                    try:
                        if json.loads(request("GET", "/api/health"))["status"] == "ok":
                            break
                    except OSError:
                        time.sleep(0.1)
                else:
                    raise TimeoutError()
                assert b"MSHD" in request("GET", "/")
                assert b"centers" in request("GET", "/static/atlas.json")
                assert b"Leaflet" in request("GET", "/static/leaflet/leaflet.js")
                n = json.loads(request("GET", "/api/reports"))["summary"]["total"]
                if args:
                    assert n == 97
                    points = json.loads(request("GET", "/api/reports?map=1"))["points"]
                    assert len(points) == 6 and sum(g["n"] for g in points) == 97
                    assert all(g["simulated"] for g in points)
                    print("Demo database isolated, 97 records, six map groups")
                elif not (tmp / "backups").exists():
                    assert n == 0
                    request(
                        "POST",
                        "/api/reports",
                        b'{"id":"632626200206202105220204001010302001","desc":"500","geo":{"lon":98.21,"lat":34.91,"radii":[5,10]}}',
                    )
                    run("scripts/backup.py")
                    print("Empty database, insert, live snapshot ok")
                else:
                    assert n == 1
                    point = json.loads(request("GET", "/api/reports?map=1"))["points"][0]
                    assert point["radii"] == [5, 10] and not point["simulated"]
                    print("Restart after restore, including reported coverage, ok")
            finally:
                p.terminate()
                p.wait(10)
            if not args and not (tmp / "original").exists():
                (tmp / "original").mkdir()
                for file in (tmp / "data").glob("reports.db*"):
                    file.rename(tmp / "original" / file.name)
                run("scripts/backup.py", "--restore", str(next((tmp / "backups").glob("*.db"))))
    print("PASS clean release smoke test")


if __name__ == "__main__":
    main()
