"""Flask Blueprint 注册与公共请求体解析工具。"""

from __future__ import annotations

from typing import Any

from flask import Flask, request


def json_body() -> dict[str, Any]:
    """要求请求体必须是 JSON 对象，拒绝数组或标量。"""
    value = request.get_json()
    if not isinstance(value, dict):
        raise ValueError("请提交 JSON 对象")
    return value


def register_blueprints(app: Flask) -> None:
    """将各业务路由模块注册到应用实例。"""
    from mshd.routes.admin import bp as admin_bp
    from mshd.routes.codec_api import bp as codec_bp
    from mshd.routes.reports import bp as reports_bp

    app.register_blueprint(codec_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(admin_bp)
