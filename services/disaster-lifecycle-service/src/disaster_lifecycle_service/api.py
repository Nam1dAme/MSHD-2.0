"""灾情治理写接口（/api/reports/<code>、/api/files/<code>、/api/expire）。"""

from __future__ import annotations

import io

from flask import Blueprint, abort, current_app, g, jsonify, request, send_file

from disaster_lifecycle_service.domain_aggregate import disaster_record as records
from disaster_lifecycle_service.lifecycle_engine.history import history, parse_status, preserve, transition
from disaster_lifecycle_service.lifecycle_engine.retention import expire as expire_records
from iam_audit_service.audit_collector.append_only import record as record_audit
from mshd_shared.database import write_tx
from mshd_shared.web import json_body

bp = Blueprint("disaster_lifecycle", __name__, url_prefix="/api")


@bp.route("/reports/<code>", methods=["GET", "PATCH", "DELETE"])
def report(code: str):
    """查询详情、修订有效记录，或将记录归档。"""
    db = g.db
    if request.method == "GET":
        row = records.get_record(db, code, parse_status(request.args.get("status", "active")))
        if row is None:
            abort(404)
        return jsonify(**row)

    with write_tx(db):
        row = records.get_record(db, code, status=None)
        if row is None:
            abort(404)
        if request.method == "PATCH":
            if row["status"] != "active":
                abort(404)
            data = json_body()
            if "desc" not in data and "geo" not in data:
                raise ValueError("请提交说明或位置")
            desc = records.description(data["desc"]) if "desc" in data else None
            records.update_desc(db, code, desc)
            if "geo" in data:
                records.set_geo(db, code, data["geo"], row["geo"] is not None and row["geo"]["simulated"])
            if records.get_record(db, code) != row:
                preserve(db, row, "patch")
                record_audit(db, "patch", code, 1)
        else:
            if row["status"] != "archived":
                transition(db, row, "archived")
                record_audit(db, "archive", code, 1)

    if request.method == "DELETE":
        return jsonify(deleted=1)
    return jsonify(updated=1)


@bp.get("/reports/<code>/history")
def versions(code: str):
    g.db.execute("BEGIN")
    result = history(g.db, code)
    if result is None:
        abort(404)
    return jsonify(result)


@bp.get("/files/<code>")
def file(code: str):
    """按编码读取原始媒体字节；载体 4 或带 download=1 时强制附件下载。"""
    row = records.attachment(g.db, code, parse_status(request.args.get("status", "active")))
    if not row:
        abort(404)
    return send_file(
        io.BytesIO(row[0]),
        mimetype=row[1],
        download_name=code + "." + row[2],
        as_attachment=code[29] == "4" or request.args.get("download") == "1",
    )


@bp.post("/expire")
def expire():
    """手动触发过期记录清理，要求显式传入 confirm=true。"""
    if json_body().get("confirm") is not True:
        raise ValueError("请确认清理")
    days = int(current_app.config["MSHD_DAYS"])
    return jsonify(expired=expire_records(g.db, days))
