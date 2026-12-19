"""多源接入与编解码接口。

路径清单：
- POST /api/codec、POST /api/codec/validate
- POST /api/import、GET /api/import/batches、GET /api/import/batches/<id>
- GET /api/import/batches/<id>/report?format=csv|xlsx
- POST /api/reports（单条文字报送）
"""

from __future__ import annotations

from flask import Blueprint, Response, abort, g, jsonify, request

from ingestion_service import codec
from ingestion_service.batch_report.report_builder import get_batch, list_batches
from ingestion_service.batch_report.report_exporter import export_csv, export_xlsx
from ingestion_service.orchestrator.batch_orchestrator import ingest_text, ingest_upload
from mshd_shared.web import json_body

bp = Blueprint("ingestion", __name__, url_prefix="/api")


@bp.post("/codec")
def translate():
    """解析完整 36 位编码，或由 7 段字段组装并校验语义。"""
    data = json_body()
    code = data["id"] if "id" in data else codec.encode(data)
    return jsonify(codec.decode(code, g.db))


@bp.post("/codec/validate")
def validate_code():
    """校验单个编码或批量 ids，返回 valid/errors（含错误码与修复建议）及解码结果。"""
    data = json_body()
    if "ids" in data:
        ids = data["ids"]
        if not isinstance(ids, list) or len(ids) > 5000:
            raise ValueError("ids 须为不超过 5000 项的数组")
        results = [codec.validate(item, g.db) for item in ids]
        invalid = sum(1 for item in results if not item["valid"])
        return jsonify(
            total=len(results),
            valid=len(results) - invalid,
            invalid=invalid,
            results=results,
        )
    code = data["id"] if "id" in data else codec.encode(data)
    return jsonify(codec.validate(code, g.db))


@bp.post("/reports")
def submit_report():
    """接入单条文字报送及可选空间范围。"""
    inserted = ingest_text(g.db, json_body())
    return jsonify(inserted=inserted), 201


@bp.post("/import")
def upload():
    """批量导入电子表格（CSV/XLS/XLSX）或命名多媒体附件，支持 on_error=continue 部分成功。"""
    files = request.files.getlist("file")
    return jsonify(ingest_upload(g.db, files, request.form)), 201


@bp.get("/import/batches")
def import_batches():
    """返回最近的导入批次摘要列表。"""
    raw = request.args.get("limit", "20")
    try:
        limit = int(raw)
    except ValueError:
        raise ValueError("limit 应为整数") from None
    if not 1 <= limit <= 200:
        raise ValueError("limit 范围 1 至 200")
    return jsonify(list_batches(g.db, limit))


@bp.get("/import/batches/<batch_id>")
def import_batch(batch_id: str):
    """返回单个导入批次摘要及全部错误明细。"""
    batch = get_batch(g.db, batch_id)
    if batch is None:
        abort(404)
    return jsonify(batch)


@bp.get("/import/batches/<batch_id>/report")
def import_report(batch_id: str):
    """下载导入错误报告（format=csv 默认，或 xlsx）。"""
    batch = get_batch(g.db, batch_id)
    if batch is None:
        abort(404)
    fmt = request.args.get("format", "csv").strip().lower()
    if fmt == "csv":
        data = export_csv(batch)
        mimetype = "text/csv"
        filename = f"mshd-import-errors-{batch_id}.csv"
    elif fmt in ("xlsx", "excel"):
        data = export_xlsx(batch)
        mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = f"mshd-import-errors-{batch_id}.xlsx"
    else:
        raise ValueError("报告格式仅支持 csv 或 xlsx")
    return Response(
        data,
        mimetype=mimetype,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
