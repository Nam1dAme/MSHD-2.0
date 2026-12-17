"""FileUploadConnector：把 Multipart 上传流分发到对应载体解析插件。"""

from __future__ import annotations

from typing import Any, Sequence

from ingestion_service.parsers.excel_text import spreadsheet
from ingestion_service.parsers.media import media


def collect_uploads(files: Sequence[Any], mode: str | None, desc: str) -> list[dict[str, Any]]:
    """解析表格或命名多媒体附件，返回待入库记录列表。"""
    if not files:
        raise ValueError("请上传文件")
    if mode == "media":
        return [media(f.filename, f.read(), desc) for f in files]
    if len(files) == 1:
        return spreadsheet(files[0])
    raise ValueError("表格每次限一个文件")
