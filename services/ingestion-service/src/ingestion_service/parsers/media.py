"""命名多媒体附件解析器（图片/音频/视频/其他），按扩展名与文件头魔数校验载体一致性。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

# 每种扩展名对应载体码、响应类型和文件魔数。BIN 无固定文件头。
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
    # MP4 的类型标记位于第 5 字节；MP3 可能直接以音频帧同步头开始。
    ok = content.startswith(signature, 4 if ext == "mp4" else 0)
    if ext == "mp3" and len(content) > 1 and content[0] == 255 and content[1] & 224 == 224:
        ok = True
    if not ok or (ext == "wav" and content[8:12] != b"WAVE"):
        raise ValueError("文件头与格式不符")
    return dict(id=code, desc=desc, ext=ext, mime=mime, payload=content)
