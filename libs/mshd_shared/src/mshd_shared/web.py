"""Flask 请求体解析工具。"""

from __future__ import annotations

from typing import Any

from flask import request


def json_body() -> dict[str, Any]:
    """要求请求体必须是 JSON 对象，拒绝数组或标量。"""
    value = request.get_json()
    if not isinstance(value, dict):
        raise ValueError("请提交 JSON 对象")
    return value
