"""MSHD 2.0 Flask 应用工厂、请求防护与 Waitress 启动入口。"""

from __future__ import annotations

import hmac
import logging
import os
import sys
import threading
from pathlib import Path
from typing import Sequence

from mshd.config import (
    DEFAULT_RETENTION_DAYS,
    EXPIRY_INTERVAL_SECONDS,
    MAX_CONTENT_LENGTH,
    MAX_FORM_PARTS,
    MAX_WAITRESS_BODY,
    STATIC_DIR,
    default_db_path,
    ensure_vendor_path,
    parse_int_env,
)

ensure_vendor_path()

from flask import Flask, abort, g, jsonify, request  # noqa: E402
from waitress import serve  # noqa: E402
from werkzeug.exceptions import HTTPException  # noqa: E402

from mshd import store  # noqa: E402
from mshd.routes import register_blueprints  # noqa: E402

ERROR_MESSAGES: dict[int, str] = {
    404: "记录或路径不存在",
    413: "单次请求最多 25 MiB",
    415: "请使用 application/json 格式提交",
    401: "请输入访问令牌",
    403: "跨站请求被拒绝",
    400: "请求格式错误",
}


def create_app(
    path: Path | str,
    days: int = DEFAULT_RETENTION_DAYS,
    key: str = "",
    demo: bool = False,
) -> Flask:
    """组装一套独立服务实例；数据库路径由调用方传入，便于测试完全隔离。"""
    if not 1 <= days <= 36500:
        raise ValueError("保留天数范围 1 至 36500")

    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
    app.config.update(
        MAX_CONTENT_LENGTH=MAX_CONTENT_LENGTH,
        MAX_FORM_PARTS=MAX_FORM_PARTS,
        MSHD_DAYS=days,
        MSHD_DEMO=demo,
    )
    app.json.ensure_ascii = False
    store.init(path)

    @app.before_request
    def prepare():
        if not request.path.startswith("/api/"):
            return
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            abort(403)
        if request.method not in ("GET", "HEAD") and request.headers.get("Origin") not in (
            None,
            request.host_url.rstrip("/"),
        ):
            abort(403)
        if (
            key
            and request.path != "/api/health"
            and not hmac.compare_digest(
                request.headers.get("Authorization", "").encode(),
                ("Bearer " + key).encode(),
            )
        ):
            abort(401)
        g.db = store.connect(path)

    @app.teardown_request
    def close(error):
        if hasattr(g, "db"):
            g.db.close()

    @app.after_request
    def headers(res):
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; "
            "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'"
        )
        if request.path.startswith("/static/"):
            res.headers["Cache-Control"] = "public, max-age=86400"
        elif request.path.startswith("/api/"):
            res.headers["Cache-Control"] = "no-store"
        else:
            res.headers["Cache-Control"] = "no-cache"
        return res

    @app.errorhandler(ValueError)
    def invalid(exc: ValueError):
        return jsonify(error=str(exc)), 409 if isinstance(exc, store.Conflict) else 400

    @app.errorhandler(HTTPException)
    def failed(exc: HTTPException):
        code = exc.code or 500
        return jsonify(error=ERROR_MESSAGES.get(code, exc.name)), code

    @app.errorhandler(Exception)
    def server_error(exc: Exception):
        logging.exception("unhandled exception on %s", request.path)
        if request.path.startswith("/api/"):
            return jsonify(error="服务器内部错误，请查看日志"), 500
        return "服务器内部错误", 500

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    register_blueprints(app)
    return app


def _start_expiry_worker(path: Path, days: int) -> None:
    """正式库启动时执行一次过期淘汰，并启动后台周期清理线程。"""
    stop_event = threading.Event()

    def clean() -> None:
        db = store.connect(path)
        try:
            store.expire(db, days)
        finally:
            db.close()

    def timer() -> None:
        while not stop_event.wait(EXPIRY_INTERVAL_SECONDS):
            try:
                clean()
            except Exception:
                logging.exception("expiry failed")

    clean()
    threading.Thread(target=timer, daemon=True).start()


def main(argv: Sequence[str] | None = None) -> None:
    """读取环境变量并启动 Waitress WSGI 服务。"""
    args = list(sys.argv[1:] if argv is None else argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    host = os.getenv("MSHD_HOST", "127.0.0.1")
    port = parse_int_env("MSHD_PORT", 8066)
    days = parse_int_env("MSHD_DAYS", DEFAULT_RETENTION_DAYS)
    key = os.getenv("MSHD_TOKEN", "")
    if host not in ("localhost", "127.0.0.1", "::1") and len(key) < 24:
        sys.exit("网络部署请设置至少 24 字符的 MSHD_TOKEN")

    demo = "--demo" in args
    path = default_db_path(demo)
    app = create_app(path, days, key, demo)
    if demo:
        from mshd import seed

        seed.load(path)
    else:
        _start_expiry_worker(path, days)

    print(f"MSHD 2.0   http://{host}:{port}   {path.name}", flush=True)
    serve(app, host=host, port=port, threads=8, max_request_body_size=MAX_WAITRESS_BODY)


if __name__ == "__main__":
    main()
