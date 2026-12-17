"""多源接入与编解码接口（/api/codec、/api/import、POST /api/reports）。"""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from ingestion_service import codec
from ingestion_service.orchestrator.batch_orchestrator import ingest_text, ingest_upload
from mshd_shared.web import json_body

bp = Blueprint("ingestion", __name__, url_prefix="/api")


@bp.post("/codec")
def translate():
    """解析完整 36 位编码，或由 7 段字段组装并校验语义。"""
    data = json_body()
    code = data["id"] if "id" in data else codec.encode(data)
    return jsonify(codec.decode(code, g.db))


@bp.post("/reports")
def submit_report():
    """接入单条文字报送及可选空间范围。"""
    inserted = ingest_text(g.db, json_body())
    return jsonify(inserted=inserted), 201


@bp.post("/import")
def upload():
    """批量导入电子表格（CSV/XLS/XLSX）或命名多媒体附件。"""
    files = request.files.getlist("file")
    inserted = ingest_upload(g.db, files, request.form)
    return jsonify(inserted=inserted), 201
