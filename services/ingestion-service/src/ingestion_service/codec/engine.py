"""36 位编码编解码流水线。

decode 按顺序完成：结构/时间戳校验 → 来源与载体码校验 → 灾种-子类-指标联动校验
→ 区划快照校验，最后组装语义字典。核心只依赖内存字典快照与只读区划目录。
"""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime
from typing import Any

from standard_geo_service.admin_division.region_directory import find_region
from standard_geo_service.coding_spec import rule_book


def encode(parts: dict[str, Any]) -> str:
    """按定宽顺序拼接 7 段数字字段，调用方应继续通过 decode 校验组合合法性。"""
    keys = ("region", "time", "source", "carrier", "category", "subtype", "metric")
    for key, width in zip(keys, (12, 14, 3, 1, 1, 2, 3)):
        val = parts.get(key)
        if not isinstance(val, str) or len(val) != width or not (val.isascii() and val.isdigit()):
            raise ValueError(f"{key} 需要 {width} 位数字字符串")
    return "".join(parts[k] for k in keys)


def decode(code: Any, db: sqlite3.Connection) -> dict[str, str]:
    """将 36 位一体化编码还原为语义字典；未知区划、非法日期或越界组合抛出 ValueError。"""
    if not isinstance(code, str) or not re.fullmatch("[0-9]{36}", code):
        raise ValueError("ID 必须是 36 位数字文本，Excel 请使用文本格式")
    # 前 26 位确定一次地震事件；来源、载体与灾情码区分同一事件的不同报送。
    region, date_str, src, carrier = code[:12], code[12:26], code[26:29], code[29]
    cat, sub, metric = code[30], int(code[31:33]), int(code[33:])
    try:
        occurred = datetime.strptime(date_str, "%Y%m%d%H%M%S").isoformat(" ")
    except ValueError:
        raise ValueError("震情时间无效，请检查年月日时分秒") from None
    if src not in rule_book.SOURCES or carrier not in rule_book.CARRIERS:
        raise ValueError("来源码或载体码未定义")
    # 先排除 0，再减 1 查表，防止 Python 把负下标解释为末项。
    if (
        cat not in rule_book.TYPES
        or not 1 <= sub <= len(rule_book.TYPES[cat])
        or not 1 <= metric <= len(rule_book.METRICS[cat])
    ):
        raise ValueError("灾情大类、子类或指标组合无效")
    # 保存当次查得的完整地名，历史展示不再依赖外部区划库变更。
    match = find_region(db, region)
    if not match:
        raise ValueError("区划表中没有该 12 位地理码")
    return dict(
        id=code,
        region=region,
        province=match[0],
        location=match[1],
        occurred=occurred,
        source=src,
        source_group=rule_book.GROUPS[src[0]],
        origin=rule_book.SOURCES[src],
        carrier=carrier,
        form=rule_book.CARRIERS[carrier],
        category=cat,
        kind=rule_book.CATEGORIES[cat],
        subtype=rule_book.TYPES[cat][sub - 1],
        metric=rule_book.METRICS[cat][metric - 1],
    )
