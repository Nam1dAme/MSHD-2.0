"""Bearer 访问令牌常量时间校验。"""

from __future__ import annotations

import hmac


def verify_bearer(header_value: str, key: str) -> bool:
    """校验 Authorization 头是否等于 `Bearer <key>`。"""
    return hmac.compare_digest(header_value.encode(), ("Bearer " + key).encode())
