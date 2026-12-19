"""MSHD 2.0 多源异构灾情数据一体化编码管理系统。

兼容启动包：把 libs/、services/、gateways/ 下各包的 `src` 路径加入工作区，
并对外保留 `mshd.create_app` 与 `python -m mshd` 入口。
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _base in ("libs", "services", "gateways"):
    for _src in sorted((_ROOT / _base).glob("*/src")):
        if _src.is_dir() and str(_src) not in sys.path:
            sys.path.insert(0, str(_src))

from mshd.app import create_app  # noqa: E402
from mshd_shared.config import VERSION as __version__  # noqa: E402

__all__ = ["create_app", "__version__"]
