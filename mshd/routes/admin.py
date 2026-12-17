"""审计日志与手动过期清理接口。"""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify

from mshd import store
from mshd.routes import json_body

bp = Blueprint("admin", __name__, url_prefix="/api")


@bp.get("/audit")
def audit():
    """返回最近 100 条操作审计记录。"""
    rows = g.db.execute("SELECT * FROM audit ORDER BY seq DESC LIMIT 100")
    return jsonify([dict(r) for r in rows])


@bp.post("/expire")
def expire():
    """手动触发过期记录清理，要求显式传入 confirm=true。"""
    if json_body().get("confirm") is not True:
        raise ValueError("请确认清理")
    days = int(current_app.config["MSHD_DAYS"])
    return jsonify(expired=store.expire(g.db, days))
