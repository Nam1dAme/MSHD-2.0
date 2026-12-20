"""FileUploadConnector：把 Multipart 上传流分发到对应载体解析插件。"""

from __future__ import annotations

from typing import Any, Sequence

from ingestion_service.parsers.excel_text import spreadsheet
from ingestion_service.parsers.media import media


class MediaUploadError(ValueError):
    """严格模式下保留出错文件的位置，同时维持原错误消息。"""

    def __init__(self, message: str, line: int, filename: str | None):
        super().__init__(message)
        self.line = line
        self.filename = filename


def collect_uploads(
    files: Sequence[Any], mode: str | None, desc: str, partial: bool = False
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """解析表格或命名多媒体附件。

    返回 (待入库记录列表, 解析阶段错误列表)。
    严格模式下遇到首个解析/校验错误立即抛出 ValueError（与原行为一致）；
    partial=True 时隔离单个媒体文件的错误，继续收集其余合法文件。
    """
    if not files:
        raise ValueError("请上传文件")
    if mode == "media":
        items: list[dict[str, Any]] = []
        errors: list[dict[str, Any]] = []
        for line, upload in enumerate(files, 1):
            name = getattr(upload, "filename", None)
            try:
                item = media(name, upload.read(), desc)
            except ValueError as exc:
                if not partial:
                    raise MediaUploadError(str(exc), line, name) from exc
                errors.append(
                    {
                        "line": line,
                        "target": name,
                        "error": str(exc),
                        "raw_value": name,
                    }
                )
            else:
                # 前面的文件可能已被隔离，后续入库错误仍需使用原始序号。
                item["line"] = line
                items.append(item)
        return items, errors
    if len(files) == 1:
        return spreadsheet(files[0]), []
    raise ValueError("表格每次限一个文件")
