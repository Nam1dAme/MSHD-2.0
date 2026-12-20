"""命名多媒体附件解析器（图片/音频/视频/其他），按扩展名与文件头魔数校验载体一致性。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mshd_shared.config import ensure_vendor_path

ensure_vendor_path()
import filetype  # noqa: E402  # GitHub h2non/filetype.py v1.2.0（MIT）：魔数文件类型识别

# 每种扩展名对应载体码、响应类型和兼容文件头魔数。BIN 无固定文件头。
FORMATS: dict[str, tuple[str, str, bytes]] = {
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

# 第三方 filetype 库识别出的 MIME 与浏览器/存储约定的 MIME 可能略有差异。
_EXPECTED_MIMES: dict[str, set[str]] = {
    "png": {"image/png"},
    "jpg": {"image/jpeg"},
    "jpeg": {"image/jpeg"},
    "gif": {"image/gif"},
    "mp3": {"audio/mpeg"},
    "wav": {"audio/wav", "audio/x-wav"},
    "mp4": {"video/mp4"},
    "webm": {"video/webm"},
    "pdf": {"application/pdf"},
}


def _compatible(ext: str, content: bytes, signature: bytes) -> bool:
    """优先用 filetype.py 按魔数库识别；对短样本/库未覆盖格式回退兼容魔数校验。"""
    if ext == "bin":
        return True
    detected = filetype.match(content)
    if detected is not None:
        return detected.mime in _EXPECTED_MIMES.get(ext, set())
    # 兼容原原型支持的短文件头：MP4 类型标记位于第 5 字节；MP3 帧同步头；
    # GIF 允许 GIF8 前缀；WAV 校验 WAVE 标记。
    ok = content.startswith(signature, 4 if ext == "mp4" else 0)
    if ext == "mp3" and len(content) > 1 and content[0] == 255 and content[1] & 224 == 224:
        ok = True
    if ext == "wav":
        ok = ok and content[8:12] == b"WAVE"
    return ok


def media(name: str | None, content: bytes, desc: str) -> dict[str, Any]:
    """校验命名媒体文件的扩展名、载体位与文件头魔数，返回待入库字典。"""
    if not name or not content:
        raise ValueError("空文件或不支持的文件扩展名")
    clean = Path(str(name).replace("\\", "/"))
    code, ext = clean.stem, clean.suffix[1:].lower()
    if ext not in FORMATS:
        raise ValueError("空文件或不支持的文件扩展名")
    carrier, mime, signature = FORMATS[ext]
    if code[29:30] != carrier:
        raise ValueError("文件名应为完整 ID，载体码必须匹配文件类型")
    if not _compatible(ext, content, signature):
        raise ValueError("文件头与格式不符")
    return dict(id=code, desc=desc, ext=ext, mime=mime, payload=content)
