"""应用装配兼容入口。

实际实现在 `gateways/internal-gateway/src/internal_gateway/app.py`；
保留本模块以兼容 `python -m mshd`、`mshd.app:main` 与既有测试导入路径。
"""

from __future__ import annotations

from internal_gateway.app import create_app, main

__all__ = ["create_app", "main"]
