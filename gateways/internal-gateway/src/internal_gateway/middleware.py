"""内部网关横切治理：跨站防护、访问令牌、请求级数据库连接、安全响应头与错误处理。"""

from __future__ import annotations

import logging

from flask import Flask, abort, g, jsonify, request
from werkzeug.exceptions import HTTPException

from iam_audit_service.auth_token.bearer import verify_bearer
from mshd_shared.database import Conflict, connect

ERROR_MESSAGES: dict[int, str] = {
    404: "记录或路径不存在",
    413: "单次请求最多 25 MiB",
    415: "请使用 application/json 格式提交",
    401: "请输入访问令牌",
    403: "请求被拒绝或权限不足",
    400: "请求格式错误",
}
MANAGEMENT_READ_ENDPOINTS = {
    "iam_audit.audit",
    "ingestion.import_batches",
    "ingestion.import_batch",
    "ingestion.import_report",
}


def install_middleware(app: Flask, path, key: str, viewer_key: str) -> None:
    """注册请求前置校验、连接生命周期、响应头与统一异常处理。"""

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
        g.role = "admin"
        if key and request.path != "/api/health":
            authorization = request.headers.get("Authorization", "")
            if not verify_bearer(authorization, key):
                if not viewer_key or not verify_bearer(authorization, viewer_key):
                    abort(401)
                if request.endpoint in MANAGEMENT_READ_ENDPOINTS or (
                    request.method not in ("GET", "HEAD")
                    and request.endpoint not in ("ingestion.translate", "ingestion.validate_code")
                ):
                    abort(403)
                g.role = "viewer"
        g.db = connect(path)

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
            # 资源 URL 不带版本或哈希，更新后不能沿用旧缓存；每次用 ETag 协商，未改动时返回 304。
            res.headers["Cache-Control"] = "no-cache"
        elif request.path.startswith("/api/"):
            res.headers["Cache-Control"] = "no-store"
        else:
            res.headers["Cache-Control"] = "no-cache"
        return res

    @app.errorhandler(ValueError)
    def invalid(exc: ValueError):
        payload = {"error": str(exc)}
        report = getattr(exc, "report", None)
        if isinstance(report, dict):
            payload.update(report)
        return jsonify(payload), 409 if isinstance(exc, Conflict) else 400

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
