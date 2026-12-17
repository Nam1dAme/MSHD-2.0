"""健康检查、配置字典、区划检索与一体化编解码接口。"""

from __future__ import annotations

import functools
import sqlite3
from typing import Any

from flask import Blueprint, current_app, g, jsonify, request

from mshd import codec
from mshd.config import VERSION, regions_db_path
from mshd.routes import json_body

bp = Blueprint("codec_api", __name__, url_prefix="/api")


@functools.lru_cache(maxsize=4)
def _load_province_prefixes(regions_uri: str) -> tuple[tuple[str, str], ...]:
    """按 2 位省级编码缓存省级名称前缀，进程内仅扫描一次。"""
    db = sqlite3.connect(regions_uri, uri=True)
    try:
        rows = db.execute(
            "SELECT substr(code,1,2) pfx, province FROM regions GROUP BY pfx, province"
        ).fetchall()
        return tuple((r[1], r[0]) for r in rows)
    finally:
        db.close()


@functools.lru_cache(maxsize=256)
def _lookup_regions(regions_uri: str, q: str) -> tuple[dict[str, Any], ...]:
    """根据数字前缀或中文关键词查询最多 30 条行政区划（只读缓存）。"""
    db = sqlite3.connect(regions_uri, uri=True)
    db.row_factory = sqlite3.Row
    try:
        if q.isascii() and q.isdigit():
            rs = db.execute(
                "SELECT * FROM regions WHERE code>=? AND code<? LIMIT 30",
                (q, q + ":"),
            )
            return tuple(dict(r) for r in rs)

        compact = q.replace(" ", "")
        tokens = [t for t in q.split() if t]
        prefixes = _load_province_prefixes(regions_uri)
        matched_prov = next(
            ((name, code) for name, code in prefixes if compact.startswith(name)),
            None,
        )
        range_sql = "code>=? AND code<? AND " if matched_prov else ""
        range_params = [matched_prov[1], matched_prov[1] + ":"] if matched_prov else []

        if tokens:
            cond = " AND ".join("instr(location,?)>0" for _ in tokens)
            rows = db.execute(
                f"SELECT * FROM regions WHERE {range_sql}{cond} LIMIT 30",
                range_params + tokens,
            ).fetchall()
            if rows:
                return tuple(dict(r) for r in rows)

        if matched_prov:
            rest = compact[len(matched_prov[0]) :]
            if rest:
                rows = db.execute(
                    "SELECT * FROM regions WHERE code>=? AND code<? AND instr(replace(location,' ',''),?)>0 LIMIT 30",
                    (matched_prov[1], matched_prov[1] + ":", rest),
                ).fetchall()
                if rows:
                    return tuple(dict(r) for r in rows)

        rows = db.execute(
            f"SELECT * FROM regions WHERE {range_sql}instr(replace(location,' ',''),?)>0 LIMIT 30",
            range_params + [compact],
        ).fetchall()
        return tuple(dict(r) for r in rows)
    finally:
        db.close()


@bp.get("/health")
def health():
    """同时探测只读区划库与业务库。"""
    g.db.execute("SELECT code FROM geo.regions LIMIT 1").fetchone()
    g.db.execute("SELECT id FROM reports LIMIT 1").fetchone()
    return jsonify(status="ok", version=VERSION)


@bp.get("/config")
def config():
    """下发前端字典、保留天数与演示标记。"""
    return jsonify(
        **codec.BOOK,
        days=current_app.config["MSHD_DAYS"],
        demo=current_app.config["MSHD_DEMO"],
    )


@bp.get("/regions")
def regions():
    """按 2~40 位数字前缀或中文地名查找候选区划。"""
    q = request.args.get("q", "").strip()
    if not 2 <= len(q) <= 40:
        raise ValueError("请输入 2 至 40 位区划前缀或地名")
    uri = regions_db_path().as_uri() + "?mode=ro&immutable=1"
    return jsonify(list(_lookup_regions(uri, q)))


@bp.post("/codec")
def translate():
    """解析完整 36 位编码，或由 7 段字段组装并校验语义。"""
    data = json_body()
    code = data["id"] if "id" in data else codec.encode(data)
    return jsonify(codec.decode(code, g.db))
