"""态势查询接口（GET /api/reports）。"""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

from flask import Blueprint, abort, g, jsonify, request, send_file

from situation_analytics_service.topic_search.query import search
from situation_analytics_service.topic_search.reference import search_reference, snapshots

bp = Blueprint("situation_analytics", __name__, url_prefix="/api")


@bp.get("/reports")
def reports():
    """查询统计、分组、分页明细与地图点位。"""
    return jsonify(search(g.db, request.args))


@bp.get("/reference")
def reference():
    return jsonify(search_reference(request.args))

def attach_archive():
    # Restricted sources are private to the local installation, even with a viewer token.
    if request.remote_addr not in ("127.0.0.1", "::1") or request.host.partition(":")[0] not in ("127.0.0.1", "localhost"):
        return False
    filename = g.db.execute("PRAGMA database_list").fetchone()[2]
    if not filename:
        return False
    archive = Path(filename).with_suffix(".sources.db")
    if not archive.is_file():
        return False
    g.db.execute("ATTACH DATABASE ? AS evidence", (archive.as_uri() + "?mode=ro",))
    return bool(g.db.execute("SELECT count(*) FROM evidence.sqlite_master WHERE type='table' AND name IN ('sources','links')").fetchone()[0] == 2)


@bp.get("/reference/overview")
def overview():
    stored = attach_archive()
    if stored:
        catalog = [json.loads(row[0]) for row in g.db.execute(
            "SELECT metadata FROM evidence.sources WHERE kind='地震目录'")]
    else:
        catalog = snapshots()["catalog"]
    fields = ("id", "collection", "latitude", "longitude", "time", "mag", "magType", "depth", "source_url")
    return jsonify(stored=stored, points=[{k: r[k] for k in fields} for r in catalog])


_LIBRARY = """
WITH library AS (
 SELECT r.id uid, coalesce(l.event,'') event, r.form kind,
        substr(r.desc,1,instr(r.desc||char(10),char(10))-1) title,
        '' url, '' digest, coalesce(l.metadata,'{}') metadata, '已编码' stage,
        r.status status, r.kind category, r.desc description, r.location location,
        r.occurred occurred, 0 priority
 FROM main.reports_with_status r LEFT JOIN evidence.links l ON r.id=l.code
 UNION ALL
 SELECT uid,event,kind,title,url,digest,metadata,
        CASE WHEN kind='灾损观察' THEN '待标准化' ELSE '原始资料' END,
        '', '', '', '', '',
        CASE kind WHEN '灾损观察' THEN 1 WHEN '视频' THEN 2 WHEN '音频' THEN 3
        WHEN '图件' THEN 4 WHEN '图片' THEN 5 WHEN '缩略图' THEN 9 WHEN '地震目录' THEN 8 ELSE 6 END
 FROM evidence.sources
)
"""


@bp.get("/library")
def library():
    if not attach_archive():
        return jsonify(available=False)
    page = int(request.args.get("page", "1"))
    keyword = request.args.get("q", "").strip()
    if not 1 <= page <= 1000000 or len(keyword) > 100:
        abort(400)
    terms, args = [], []
    for name in ("event", "stage", "status", "category", "kind"):
        value = request.args.get(name)
        if value:
            terms.append(name + "=?")
            args.append(value)
    if request.args.get("observations") == "1":
        terms.append("json_extract(metadata, '$.observation_id') IS NOT NULL")
    if keyword:
        terms.append("instr(lower(uid||title||url||metadata||description||location||category||digest),lower(?))>0")
        args.append(keyword)
    where = " WHERE " + " AND ".join(terms) if terms else ""
    g.db.execute("BEGIN")
    try:
        counts = dict(g.db.execute(_LIBRARY + "SELECT kind,count(*) FROM library GROUP BY kind"))
        total = g.db.execute(_LIBRARY + "SELECT count(*) FROM library" + where, args).fetchone()[0]
        query = _LIBRARY + "SELECT * FROM library" + where + " ORDER BY priority,event,uid LIMIT 24 OFFSET ?"
        items = [dict(row) for row in g.db.execute(query, [*args, (page - 1) * 24])]
        for row in items:
            row["metadata"] = json.loads(row["metadata"])
        return jsonify(available=True, counts=counts, items=items, total=total, size=24)
    finally:
        g.db.rollback()


@bp.get("/library/file/<digest>")
def source_file(digest):
    if not attach_archive():
        abort(404)
    row = g.db.execute("SELECT kind,title,payload FROM evidence.sources WHERE uid=? AND payload IS NOT NULL",
                       (digest,)).fetchone()
    if not row:
        abort(404)
    kind, _, data = row
    if hashlib.sha256(data).hexdigest() != digest:
        abort(404)
    if kind == "网页":
        # Never serve saved HTML or its scripts in the application's origin.
        import re
        from html import unescape

        text = data.decode("utf-8", "replace")
        text = re.sub(r"(?s)<!--.*?-->", "", text)
        text = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", "", text)
        return jsonify(text="\n".join(line.strip() for line in unescape(
            re.sub(r"<[^>]*>", "\n", text)).splitlines() if line.strip()))
    mime = {"视频": "video/mp4", "音频": "audio/mpeg", "论文": "application/pdf",
            "图片": "image/png" if data.startswith(b"\x89PNG") else "image/jpeg",
            "缩略图": "image/jpeg", "图件": "image/png"}.get(kind)
    if not mime:
        abort(404)
    return send_file(io.BytesIO(data), mimetype=mime, conditional=True)
