"""五大灾情专题的统一筛选条件构造、统计分组与分页检索。"""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any, Mapping

from disaster_lifecycle_service.lifecycle_engine.history import parse_status
from mshd_shared.schema import COLS
from standard_geo_service.coding_spec.rule_book import BOOK


def predicate(args: Mapping[str, Any]) -> tuple[str, list[Any]]:
    """为统计、分页与导出构造统一的参数化 WHERE 子句。"""
    conditions = ["status=?"]
    params: list[Any] = [parse_status(args.get("status", "active"))]
    for key, table in [
        ("source", "sources"),
        ("category", "categories"),
        ("carrier", "carriers"),
        ("province", None),
    ]:
        value = args.get(key)
        if value:
            if table and value not in BOOK[table]:
                raise ValueError("筛选代码无效")
            conditions.append(key + "=?")
            params.append(value)
    q = str(args.get("q", "")).strip()
    if q:
        if len(q) > 100:
            raise ValueError("关键词最长 100 字")
        conditions.append(
            "(instr(id,?) OR instr(location,?) OR instr(desc,?) OR instr(subtype,?) OR instr(metric,?) OR instr(origin,?))"
        )
        params.extend([q] * 6)
    for key, operator, end in [("start", ">=", " 00:00:00"), ("end", "<=", " 23:59:59")]:
        if args.get(key):
            try:
                parsed = date.fromisoformat(args[key]).isoformat()
            except ValueError:
                raise ValueError("日期格式应为 YYYY-MM-DD") from None
            conditions.append("occurred" + operator + "?")
            params.append(parsed + end)
    if args.get("start") and args.get("end") and params[-1] < params[-2]:
        raise ValueError("起始日不能晚于结束日")
    return " FROM reports_with_status WHERE " + " AND ".join(conditions), params


def search(
    db: sqlite3.Connection, args: Mapping[str, Any], all_rows: bool = False
) -> sqlite3.Cursor | dict[str, Any]:
    """导出返回游标；列表查询在一致只读快照内汇总统计、分组、分页明细与地图点位。"""
    where, params = predicate(args)
    query = f"SELECT {COLS}" + where + " ORDER BY occurred DESC,id"
    if all_rows:
        return db.execute(query, params)
    try:
        page, size = int(args.get("page", 1)), int(args.get("size", 10))
    except ValueError:
        raise ValueError("分页参数应为整数") from None
    if not 1 <= size <= 100 or not 1 <= page <= 10**8:
        raise ValueError("分页参数超出范围")
    db.execute("BEGIN")
    try:
        summary = db.execute(
            "SELECT count(*) total,count(distinct substr(id,1,26)) events,"
            "count(distinct province) provinces,count(ext) files" + where,
            params,
        ).fetchone()

        def groups(field: str, order: str = "n DESC", limit: int = 10) -> list[dict[str, Any]]:
            sql = (
                f"SELECT {field} label,count(*) n"
                + where
                + f" GROUP BY label ORDER BY {order},label LIMIT {limit}"
            )
            return [dict(r) for r in db.execute(sql, params)]

        rows = db.execute(query + " LIMIT ? OFFSET ?", params + [size, (page - 1) * size])
        result: dict[str, Any] = dict(
            summary=dict(summary),
            kinds=groups("kind"),
            areas=groups("province", limit=40),
            days=groups("substr(occurred,1,10)", "label DESC", 14)[::-1],
            items=[dict(r) for r in rows],
            page=page,
            size=size,
        )
        if args.get("map") == "1":
            from situation_analytics_service.spatial_query.map import map_groups

            result["points"] = map_groups(db, where, params)
        return result
    finally:
        db.rollback()
