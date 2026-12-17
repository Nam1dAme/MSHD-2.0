"""MSHD 2.0 多源异构灾情数据一体化编码管理系统。"""

from mshd.app import create_app
from mshd.config import VERSION as __version__

__all__ = ["create_app", "__version__"]
