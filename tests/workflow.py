"""在临时空库上运行端到端浏览器读写验收，不触碰正式或演示库。"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from threading import Thread

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from mshd import app  # noqa: E402

# mshd 会先装载离线发布包中的 lib/vendor。
# isort: split
from waitress import create_server  # noqa: E402


def run(script):
    (root / "tmp").mkdir(exist_ok=True)
    # 浏览器会执行真实写入和删除，所有操作都指向本次临时库。
    with tempfile.TemporaryDirectory(dir=root / "tmp") as td:
        srv = create_server(app.create_app(Path(td) / "ui.db"), host="127.0.0.1", port=0)
        t = Thread(target=srv.run, daemon=True)
        t.start()
        try:
            env = dict(os.environ, BASE_URL="http://127.0.0.1:" + str(srv.effective_port))
            subprocess.run(["node", script], cwd=root, env=env, check=True)
        finally:
            srv.close()
            t.join(2)


if __name__ == "__main__":
    run("tests/workflow.cjs")
    run("tests/import_ui.cjs")
