"""项目路径、运行时常量与环境变量解析。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

VERSION = "2.0"

PACKAGE_DIR = Path(__file__).resolve().parent
ROOT = PACKAGE_DIR.parent
DATA_DIR = ROOT / "data"
STATIC_DIR = ROOT / "static"
SAMPLES_DIR = ROOT / "samples"
VENDOR_DIR = ROOT / "lib" / "vendor"
SCHEMA_PATH = PACKAGE_DIR / "schema.sql"

MAX_CONTENT_LENGTH = 25 * 1024**2
MAX_WAITRESS_BODY = 26 * 1024**2
MAX_FORM_PARTS = 50
MAX_DESC = 2000
MAX_IMPORT_ROWS = 1000
MAX_XLSX_BYTES = 32 * 1024**2
DEFAULT_RETENTION_DAYS = 180
MIN_AUDIT_RETENTION_DAYS = 90
EXPIRY_INTERVAL_SECONDS = 600


def ensure_vendor_path() -> None:
    """优先使用当前环境依赖，仅在离线打包场景下以低优先级追加 lib/vendor。"""
    if VENDOR_DIR.is_dir() and str(VENDOR_DIR) not in sys.path:
        sys.path.append(str(VENDOR_DIR))


def regions_db_path() -> Path:
    """返回只读区划库路径，可通过 MSHD_REGIONS_DB 覆盖。"""
    custom = os.getenv("MSHD_REGIONS_DB", "").strip()
    return Path(custom).resolve() if custom else (DATA_DIR / "regions.db").resolve()


def default_db_path(demo: bool = False) -> Path:
    """返回业务库路径；非演示模式支持通过 MSHD_DB 指定外部路径。"""
    if demo:
        return (DATA_DIR / "demo.db").resolve()
    custom = os.getenv("MSHD_DB", "").strip()
    return Path(custom).resolve() if custom else (DATA_DIR / "reports.db").resolve()


def parse_int_env(name: str, default: int) -> int:
    """解析整数类型环境变量，非法值立即给出清晰错误并退出。"""
    raw = os.getenv(name, str(default))
    try:
        return int(raw)
    except ValueError:
        sys.exit(f"环境变量 {name} 必须是整数，当前值: {raw!r}")
