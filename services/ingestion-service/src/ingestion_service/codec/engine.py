"""36 位编码编解码流水线与可诊断校验。

decode 按顺序完成：结构/时间戳校验 → 来源与载体码校验 → 灾种-子类-指标联动校验
→ 区划快照校验，最后组装语义字典；diagnose 一次性收集全部问题（含错误码与修复建议），
供 /api/codec/validate 与导入错误报告复用。
"""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime
from typing import Any

from standard_geo_service.admin_division.region_directory import find_region
from standard_geo_service.coding_spec import rule_book

from ingestion_service.batch_report.error_catalog import make_issue


def encode(parts: dict[str, Any]) -> str:
    """按定宽顺序拼接 7 段数字字段，调用方应继续通过 decode 校验组合合法性。"""
    keys = ("region", "time", "source", "carrier", "category", "subtype", "metric")
    for key, width in zip(keys, (12, 14, 3, 1, 1, 2, 3)):
        val = parts.get(key)
        if not isinstance(val, str) or len(val) != width or not (val.isascii() and val.isdigit()):
            raise ValueError(f"{key} 需要 {width} 位数字字符串")
    return "".join(parts[k] for k in keys)


def diagnose(code: Any, db: sqlite3.Connection) -> list[dict[str, str]]:
    """对编码做多级校验，返回全部发现的问题（空列表表示合法）。"""
    if not isinstance(code, str) or not re.fullmatch("[0-9]{36}", code):
        return [make_issue("E101")]
    # 地理码与时间只描述报送属性，跨来源的事件匹配规则由 Q02/Q04 确认。
    region, date_str, src, carrier = code[:12], code[12:26], code[26:29], code[29]
    cat, sub, metric = code[30], int(code[31:33]), int(code[33:])
    issues: list[dict[str, str]] = []
    try:
        datetime.strptime(date_str, "%Y%m%d%H%M%S")
    except ValueError:
        issues.append(make_issue("E102"))
    if src not in rule_book.SOURCES or carrier not in rule_book.CARRIERS:
        issues.append(make_issue("E103"))
    # 先排除 0，再减 1 查表，防止 Python 把负下标解释为末项。
    if (
        cat not in rule_book.TYPES
        or not 1 <= sub <= len(rule_book.TYPES[cat])
        or not 1 <= metric <= len(rule_book.METRICS[cat])
    ):
        issues.append(make_issue("E104"))
    if find_region(db, region) is None:
        issues.append(make_issue("E105"))
    return issues


def decode(code: Any, db: sqlite3.Connection) -> dict[str, str]:
    """将 36 位一体化编码还原为语义字典；未知区划、非法日期或越界组合抛出 ValueError。"""
    issues = diagnose(code, db)
    if issues:
        raise ValueError(issues[0]["message"])
    region, date_str, src, carrier = code[:12], code[12:26], code[26:29], code[29]
    cat, sub, metric = code[30], int(code[31:33]), int(code[33:])
    occurred = datetime.strptime(date_str, "%Y%m%d%H%M%S").isoformat(" ")
    # 保存当次查得的完整地名，历史展示不再依赖外部区划库变更。
    province, location = find_region(db, region) or ("", "")
    return dict(
        id=code,
        region=region,
        province=province,
        location=location,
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


def validate(code: Any, db: sqlite3.Connection) -> dict[str, Any]:
    """校验单个编码并返回 {id, valid, errors[, decoded]}。"""
    issues = diagnose(code, db)
    result: dict[str, Any] = {
        "id": code if isinstance(code, str) else str(code),
        "valid": not issues,
        "errors": issues,
    }
    if not issues:
        result["decoded"] = decode(code, db)
    return result
