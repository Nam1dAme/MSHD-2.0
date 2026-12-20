"""Local-only design preview. Uses existing prototype fixtures in a temporary DB."""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from flask import abort, request, send_from_directory  # noqa: E402
from waitress import create_server  # noqa: E402

from mshd import create_app, seed  # noqa: E402


def preview(db):
    app = create_app(db, demo=True)
    seed.load(db)

    @app.before_request
    def read_only():
        if request.method not in {"HEAD", "GET"}:
            abort(403)

    @app.get("/design/<name>")
    def design(name):
        if name not in {
            "index.html", "review.js", "map.js", "style.css",
            "baseline.css", "mark.svg", "state.js", "charts.js", "table.js",
        }:
            abort(404)
        return send_from_directory(Path(__file__).parent.resolve(), name)

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8077)
    parser.add_argument("--check", action="store_true", help="Run headless review checks")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        server = create_server(
            preview(Path(folder) / "prototype.db"),
            host="127.0.0.1",
            port=0 if args.check else args.port,
        )
        base = f"http://127.0.0.1:{server.effective_port}"
        print(f"{base}/design/index.html", flush=True)
        if not args.check:
            try:
                server.run()
            finally:
                server.close()
            return
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        try:
            subprocess.run(
                ["node", "tests/prototype.cjs"],
                cwd=ROOT,
                env=dict(os.environ, BASE_URL=base),
                check=True,
                timeout=100,
            )
        finally:
            server.close()
            thread.join(3)


if __name__ == "__main__":
    main()
