"""灾情记录增删改查、批量导入、原件下载与 CSV 导出接口。"""

from __future__ import annotations

import io

from flask import Blueprint, Response, abort, g, jsonify, request, send_file

from mshd import ingest, store
from mshd.routes import json_body

bp = Blueprint("reports", __name__, url_prefix="/api")


@bp.route("/reports", methods=["GET", "POST"])
def reports():
    """GET 查询统计与分页明细；POST 接入单条文字报送及可选空间范围。"""
    if request.method == "GET":
        return jsonify(store.search(g.db, request.args))
    data = json_body()
    inserted = store.insert(
        g.db,
        [dict(id=data.get("id"), desc=data.get("desc", ""), geo=data.get("geo"))],
    )
    return jsonify(inserted=inserted), 201


@bp.post("/import")
def upload():
    """批量导入电子表格（CSV/XLS/XLSX）或命名多媒体附件。"""
    files = request.files.getlist("file")
    if not files:
        raise ValueError("请上传文件")
    if request.form.get("mode") == "media":
        items = [
            ingest.media(f.filename, f.read(), request.form.get("desc", ""))
            for f in files
        ]
    elif len(files) == 1:
        items = ingest.spreadsheet(files[0])
    else:
        raise ValueError("表格每次限一个文件")
    return jsonify(inserted=store.insert(g.db, items)), 201


@bp.route("/reports/<code>", methods=["GET", "PATCH", "DELETE"])
def report(code: str):
    """查询单条详情、修订说明/空间位置，或永久删除记录与附件。"""
    db = g.db
    if request.method == "GET":
        row = db.execute(
            "SELECT " + store.COLS + " FROM reports WHERE id=?", (code,)
        ).fetchone()
        if row is None:
            abort(404)
        return jsonify(**dict(row), geo=store.get_geo(db, code))

    with store.write_tx(db):
        if request.method == "PATCH":
            data = json_body()
            if "desc" not in data and "geo" not in data:
                raise ValueError("请提交说明或位置")
            desc = store.description(data["desc"]) if "desc" in data else None
            n = db.execute(
                "UPDATE reports SET desc=COALESCE(?,desc) WHERE id=?",
                (desc, code),
            ).rowcount
        else:
            n = db.execute("DELETE FROM reports WHERE id=?", (code,)).rowcount
        if not n:
            abort(404)
        if request.method == "PATCH" and "geo" in data:
            store.set_geo(db, code, data["geo"])
        store.log(db, request.method.lower(), code, 1)

    if request.method == "DELETE":
        return jsonify(deleted=1)
    return jsonify(updated=1)


@bp.get("/files/<code>")
def file(code: str):
    """按编码读取原始媒体字节；载体 4 或带 download=1 时强制附件下载。"""
    row = g.db.execute(
        "SELECT payload,mime,ext FROM reports WHERE id=? AND ext IS NOT NULL", (code,)
    ).fetchone()
    if not row:
        abort(404)
    return send_file(
        io.BytesIO(row[0]),
        mimetype=row[1],
        download_name=code + "." + row[2],
        as_attachment=code[29] == "4" or request.args.get("download") == "1",
    )


@bp.get("/export")
def export():
    """按当前筛选条件导出全部命中记录为带 UTF-8 BOM 的 CSV。"""
    return Response(
        ingest.export(store.search(g.db, request.args, True)),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=mshd.csv"},
    )
