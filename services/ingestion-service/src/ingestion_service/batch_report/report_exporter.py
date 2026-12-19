"""导入错误报告导出（CSV / XLSX）。"""

from __future__ import annotations

import csv
import io
from typing import Any, Mapping

from mshd_shared.config import ensure_vendor_path

ensure_vendor_path()
from openpyxl import Workbook  # noqa: E402

CSV_HEADERS = [
    "batch_id",
    "line",
    "target",
    "error_code",
    "field",
    "message",
    "suggestion",
    "raw_value",
]


def _rows(batch: Mapping[str, Any]) -> list[list[Any]]:
    return [
        [
            batch["batch_id"],
            error.get("line"),
            error.get("target"),
            error.get("error_code"),
            error.get("field"),
            error.get("message"),
            error.get("suggestion"),
            error.get("raw_value"),
        ]
        for error in batch.get("errors", [])
    ]


def _safe(value: Any) -> Any:
    """防止错误文本以公式前缀开头导致表格公式注入。"""
    if isinstance(value, str) and value[:1] in ("=", "+", "@"):
        return "'" + value
    return value


def export_csv(batch: Mapping[str, Any]) -> bytes:
    """导出带 UTF-8 BOM 的错误报告 CSV。"""
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(CSV_HEADERS)
    for row in _rows(batch):
        writer.writerow([_safe(value) for value in row])
    return stream.getvalue().encode("utf-8-sig")


def export_xlsx(batch: Mapping[str, Any]) -> bytes:
    """导出错误报告 XLSX（首行冻结、带列宽）。"""
    book = Workbook()
    sheet = book.active
    sheet.title = "导入错误报告"
    sheet.append(CSV_HEADERS)
    for row in _rows(batch):
        sheet.append([_safe(value) for value in row])
    sheet.freeze_panes = "A2"
    widths = [18, 8, 30, 12, 16, 42, 60, 38]
    for index, width in enumerate(widths, 1):
        sheet.column_dimensions[chr(64 + index)].width = width
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()
