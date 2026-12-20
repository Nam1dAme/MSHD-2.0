"""审计日志查询接口（/api/audit）。"""

from __future__ import annotations

from flask import Blueprint, g, jsonify

from iam_audit_service.audit_collector.append_only import recent

bp = Blueprint("iam_audit", __name__, url_prefix="/api")


@bp.get("/audit")
def audit():
    """返回最近 100 条操作审计记录。"""
    return jsonify(recent(g.db))
