"""Spreadsheet and named file adapters."""

import csv
import io
import re
import zipfile
from pathlib import Path
import xlrd
import openpyxl

# 每种扩展名对应载体码、响应类型和文件头。BIN 没有固定文件头。
FORMATS = {
    "png": ("1", "image/png", b"\x89PNG\r\n\x1a\n"),
    "jpg": ("1", "image/jpeg", b"\xff\xd8\xff"),
    "gif": ("1", "image/gif", b"GIF8"),
    "mp3": ("2", "audio/mpeg", b"ID3"),
    "wav": ("2", "audio/wav", b"RIFF"),
    "mp4": ("3", "video/mp4", b"ftyp"),
    "webm": ("3", "video/webm", b"\x1aE\xdf\xa3"),
    "pdf": ("4", "application/pdf", b"%PDF-"),
    "bin": ("4", "application/octet-stream", b""),
}
FORMATS["jpeg"] = FORMATS["jpg"]

# 兼容需求文档示例（id/description）与本系统简写（id/desc）及常见中文表头。
ID_HEADERS = {"id", "编码", "编号"}
DESC_HEADERS = {"desc", "description", "描述", "说明", "灾情描述"}
NUMERIC_NEG = re.compile(r"^-\d+(?:\.\d+)?(?:\s*\S*)?$")


# 使用文件名主干作为编码，不把客户端提供的路径写入磁盘。
def media(name, content, desc):
    if not name or not content:
        raise ValueError("空文件或不支持的文件扩展名")
    clean = Path(str(name).replace("\\", "/"))
    code, ext = clean.stem, clean.suffix[1:].lower()
    if ext not in FORMATS:
        raise ValueError("空文件或不支持的文件扩展名")
    carrier, mime, signature = FORMATS[ext]
    if code[29:30] != carrier:
        raise ValueError("文件名应为完整 ID，载体码必须匹配文件类型")
    # MP4 的类型标记位于第 5 字节。MP3 可能直接以音频帧开始。
    ok = content.startswith(signature, 4 if ext == "mp4" else 0)
    if ext == "mp3" and len(content) > 1 and content[0] == 255 and content[1] & 224 == 224:
        ok = True
    if not ok or (ext == "wav" and content[8:12] != b"WAVE"):
        raise ValueError("文件头与格式不符")
    return dict(id=code, desc=desc, ext=ext, mime=mime, payload=content)


def _decode_csv_bytes(raw):
    """优先按 UTF-8（含 BOM）解码，失败时回退 GB18030 以兼容 Windows Excel 导出。"""
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("无法解析文件，请检查工作簿或 UTF-8/GB18030 编码")


def _format_cell(val):
    if val is None:
        return ""
    # xlrd 会把整数单元格读成 float（如 500 -> 500.0），还原为整数文本。
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val)


# 按扩展名逐行返回首表的数据，保留原始类型以识别失真的数值编码。
def rows(ext, raw):
    stream = io.BytesIO(raw)
    if ext == "csv":
        yield from csv.reader(io.StringIO(_decode_csv_bytes(raw)), strict=True)
    elif ext == "xlsx":
        # 先检查解压后的总大小，并逐项校验实际读取字节数，防范伪造 Zip 头炸弹。
        limit = 32 * 1024 * 1024
        with zipfile.ZipFile(stream) as z:
            if sum(i.file_size for i in z.infolist()) > limit:
                raise ValueError("解压后工作簿超过 32 MiB")
            total = 0
            for info in z.infolist():
                with z.open(info) as entry:
                    while chunk := entry.read(65536):
                        total += len(chunk)
                        if total > limit:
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


# 先解析整份输入再入库。行号从 2 起算，与电子表格中的位置一致。
def spreadsheet(upload):
    result = []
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
            if len(result) >= 1000:
                raise ValueError("每批最多 1000 行")
            # 保留非字符串类型以便 decode 识别 Excel 科学计数法失真，仅对字符串去首尾空白。
            raw_id = row[0].strip() if isinstance(row[0], str) else row[0]
            # 数字零是有效测量值，只有缺少单元格时才填空字符串。
            val = row[1] if len(row) > 1 else None
            result.append(dict(id=raw_id, desc=_format_cell(val), line=i))
    except ValueError:
        raise
    except Exception as e:
        raise ValueError("无法解析文件，请检查工作簿或 UTF-8 编码") from e
    if not result:
        raise ValueError("表格没有数据行")
    return result


# 写出带 UTF-8 签名的 CSV。说明可能被表格软件当作公式，输出前单独处理。
def export(records):
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(
        [
            "id",
            "desc",
            "location",
            "date",
            "origin",
            "carrier",
            "category",
            "subtype",
            "metric",
            "received",
            "ext",
        ]
    )
    for r in records:
        desc = r["desc"]
        stripped = desc.lstrip()
        if stripped.startswith(("=", "+", "@")) or (
            stripped.startswith("-") and not NUMERIC_NEG.match(stripped)
        ):
            desc = "'" + desc
        writer.writerow(
            [
                r["id"],
                desc,
                *[
                    r[k]
                    for k in (
                        "location",
                        "occurred",
                        "origin",
                        "form",
                        "kind",
                        "subtype",
                        "metric",
                        "received",
                        "ext",
                    )
                ],
            ]
        )
    return stream.getvalue().encode("utf-8-sig")
