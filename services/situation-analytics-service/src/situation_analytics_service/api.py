"""态势查询接口（GET /api/reports）。"""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from situation_analytics_service.topic_search.query import search

bp = Blueprint("situation_analytics", __name__, url_prefix="/api")


@bp.get("/reports")
def reports():
    """查询统计、分组、分页明细与地图点位。"""
    return jsonify(search(g.db, request.args))
