"""内部应用网关：Flask 应用工厂、生命周期任务与 Waitress 启动入口。"""

from __future__ import annotations

import logging
import os
import sys
import threading
from pathlib import Path
from typing import Sequence

from mshd_shared.config import (
    DEFAULT_RETENTION_DAYS,
    EXPIRY_INTERVAL_SECONDS,
    MAX_CONTENT_LENGTH,
    MAX_FORM_PARTS,
    MAX_WAITRESS_BODY,
    WEB_DIR,
    default_db_path,
    ensure_vendor_path,
    parse_int_env,
)

ensure_vendor_path()

from flask import Flask  # noqa: E402
from waitress import serve  # noqa: E402

from disaster_lifecycle_service import SCHEMA_PATH as LIFECYCLE_SCHEMA  # noqa: E402
from disaster_lifecycle_service import HISTORY_SCHEMA_PATH  # noqa: E402
from disaster_lifecycle_service.lifecycle_engine.retention import expire  # noqa: E402
from iam_audit_service import SCHEMA_PATH as AUDIT_SCHEMA  # noqa: E402
from ingestion_service import SCHEMA_PATH as INGESTION_SCHEMA  # noqa: E402
from internal_gateway.middleware import install_middleware  # noqa: E402
from internal_gateway.routing import register_routes  # noqa: E402
from mshd_shared.database import connect, init  # noqa: E402


def create_app(
    path: Path | str,
    days: int = DEFAULT_RETENTION_DAYS,
    key: str = "",
    demo: bool = False,
    viewer_key: str = "",
) -> Flask:
    """组装一套独立服务实例；数据库路径由调用方传入，便于测试完全隔离。"""
    if not 1 <= days <= 36500:
        raise ValueError("保留天数范围 1 至 36500")

    app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="/static")
    app.config.update(
        MAX_CONTENT_LENGTH=MAX_CONTENT_LENGTH,
        MAX_FORM_PARTS=MAX_FORM_PARTS,
        MSHD_DAYS=days,
        MSHD_DEMO=demo,
    )
    app.json.ensure_ascii = False
    if viewer_key and (not key or viewer_key == key):
        raise ValueError("只读令牌需要搭配不同的管理员令牌")
    init(path, (INGESTION_SCHEMA, LIFECYCLE_SCHEMA, HISTORY_SCHEMA_PATH, AUDIT_SCHEMA))
    install_middleware(app, path, key, viewer_key)
    register_routes(app)
    return app


def _start_expiry_worker(path: Path, days: int) -> None:
    """正式库启动时执行一次过期淘汰，并启动后台周期清理线程。"""
    stop_event = threading.Event()

    def clean() -> None:
        db = connect(path)
        try:
            expire(db, days)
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
    viewer_key = os.getenv("MSHD_VIEWER_TOKEN", "")
    if host not in ("localhost", "127.0.0.1", "::1") and len(key) < 24:
        sys.exit("网络部署请设置至少 24 字符的 MSHD_TOKEN")
    if host not in ("localhost", "127.0.0.1", "::1") and viewer_key and len(viewer_key) < 24:
        sys.exit("网络部署请设置至少 24 字符的 MSHD_VIEWER_TOKEN")

    demo = "--demo" in args
    path = default_db_path(demo)
    app = create_app(path, days, key, demo, viewer_key)
    if demo:
        from mshd import seed

        seed.load(path)
    else:
        _start_expiry_worker(path, days)

    print(f"MSHD 2.0   http://{host}:{port}   {path.name}", flush=True)
    serve(app, host=host, port=port, threads=8, max_request_body_size=MAX_WAITRESS_BODY)
