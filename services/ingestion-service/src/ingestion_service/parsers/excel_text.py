"""电子表格（CSV/XLS/XLSX）文本载体解析器。"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from pathlib import Path
from typing import Any, Iterator, Sequence

from mshd_shared.config import MAX_IMPORT_ROWS, MAX_XLSX_BYTES, ensure_vendor_path

ensure_vendor_path()
import openpyxl  # noqa: E402
import xlrd  # noqa: E402

# 兼容需求文档示例（id/description）、本系统简写（id/desc）及常见中文表头。
ID_HEADERS = {"id", "编码", "编号"}
DESC_HEADERS = {"desc", "description", "描述", "说明", "灾情描述"}


def _decode_csv_bytes(raw: bytes) -> str:
    """优先按 UTF-8（含 BOM）解码，失败时回退 GB18030 兼容 Windows Excel 导出。"""
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("无法解析文件，请检查工作簿或 UTF-8/GB18030 编码")


def _format_cell(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val)


def rows(ext: str, raw: bytes) -> Iterator[Sequence[Any]]:
    """按扩展名逐行返回首表前两列，保留原始类型以识别科学计数法失真。"""
    stream = io.BytesIO(raw)
    if ext == "csv":
        yield from csv.reader(io.StringIO(_decode_csv_bytes(raw)), strict=True)
    elif ext == "xlsx":
        with zipfile.ZipFile(stream) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_XLSX_BYTES:
                raise ValueError("解压后工作簿超过 32 MiB")
            total = 0
            for info in z.infolist():
                with z.open(info) as entry:
                    while chunk := entry.read(65536):
                        total += len(chunk)
                        if total > MAX_XLSX_BYTES:
                            raise ValueError("解压后工作簿超过 32 MiB")
        stream.seek(0)
        book = openpyxl.load_workbook(
            stream, read_only=True, data_only=True, keep_links=False
        )
        try:
            yield from book.worksheets[0].iter_rows(values_only=True, max_col=2)
        finally:
            book.close()
    elif ext == "xls":
        with xlrd.open_workbook(file_contents=raw, on_demand=True) as book:
            sheet = book.sheet_by_index(0)
            for i in range(sheet.nrows):
                yield sheet.row_values(i)[:2]
    else:
        raise ValueError("请选择 CSV、XLS 或 XLSX 文件")


def spreadsheet(upload: Any) -> list[dict[str, Any]]:
    """解析上传的电子表格，行号从 2 起算以与表格软件行号对齐。"""
    result: list[dict[str, Any]] = []
    try:
        filename = getattr(upload, "filename", None) or ""
        records = rows(Path(filename).suffix[1:].lower(), upload.read())
        headers = next(records, None)
        if headers is None:
            raise ValueError("表格没有数据行")
        cols = [str(x).strip().lower() for x in headers[:2]]
        if len(cols) < 2 or cols[0] not in ID_HEADERS or cols[1] not in DESC_HEADERS:
            raise ValueError("前两列表头应为 id 和 desc（或 description）")
        for i, row in enumerate(records, 2):
            if not any(x not in ("", None) for x in row):
                continue
            if len(result) >= MAX_IMPORT_ROWS:
                raise ValueError(f"每批最多 {MAX_IMPORT_ROWS} 行")
            raw_id = row[0].strip() if isinstance(row[0], str) else row[0]
            val = row[1] if len(row) > 1 else None
            result.append(dict(id=raw_id, desc=_format_cell(val), line=i))
    except ValueError:
        raise
    except Exception as e:
        raise ValueError("无法解析文件，请检查工作簿或 UTF-8 编码") from e
    if not result:
        raise ValueError("表格没有数据行")
    return result
