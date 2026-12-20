"""打开隔离的两个实例，测试浏览器操作，不接触实际业务库。"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from threading import Thread

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from mshd import app, seed  # noqa: E402

# mshd 会先装载离线发布包中的 lib/vendor。
# isort: split
from waitress import create_server  # noqa: E402


def main():
    (root / "tmp").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root / "tmp") as td:
        servers = []
        env = dict(os.environ)
        try:
            for demo in (True, False):
                path = Path(td) / ("demo.db" if demo else "formal.db")
                service = app.create_app(path, demo=demo)
                if demo:
                    seed.load(path)
                srv = create_server(service, host="127.0.0.1", port=0)
                t = Thread(target=srv.run, daemon=True)
                t.start()
                servers.append((srv, t))
                env["DEMO_URL" if demo else "EMPTY_URL"] = "http://127.0.0.1:" + str(
                    srv.effective_port
                )
            subprocess.run(["node", "tests/atlas_workspace.cjs"], cwd=root, env=env, check=True)
            subprocess.run(["node", "tests/dossier_ui.cjs"], cwd=root, env=env, check=True)
            subprocess.run(["node", "tests/map_ui.cjs"], cwd=root, env=env, check=True)
        finally:
            for srv, t in servers:
                srv.close()
                t.join(2)


if __name__ == "__main__":
    main()
