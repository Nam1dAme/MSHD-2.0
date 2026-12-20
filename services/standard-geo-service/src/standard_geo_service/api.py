"""编码规范字典、区划检索接口（/api/config、/api/regions）。"""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request

from mshd_shared.config import regions_db_path
from standard_geo_service.admin_division.region_directory import lookup_regions
from standard_geo_service.coding_spec.rule_book import BOOK

bp = Blueprint("standard_geo", __name__, url_prefix="/api")


@bp.get("/config")
def config():
    """下发前端字典、保留天数与演示标记。"""
    return jsonify(
        **BOOK,
        days=current_app.config["MSHD_DAYS"],
        demo=current_app.config["MSHD_DEMO"],
        role=g.role,
    )


@bp.get("/regions")
def regions():
    """按 2~40 位数字前缀或中文地名查找候选区划。"""
    q = request.args.get("q", "").strip()
    if not 2 <= len(q) <= 40:
        raise ValueError("请输入 2 至 40 位区划前缀或地名")
    uri = regions_db_path().as_uri() + "?mode=ro&immutable=1"
    return jsonify(list(lookup_regions(uri, q)))
