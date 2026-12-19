"""地图点位按位置分组聚合。"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Sequence


def map_groups(
    db: sqlite3.Connection, where: str, params: Sequence[Any]
) -> list[dict[str, Any]]:
    """对全部命中记录按位置分组，保留每组最新一条编号，避免翻页时地图标记变化。"""
    sql = f"""
        WITH matched AS (
            SELECT id,region,location,occurred,origin,kind,subtype,metric {where}
        ), ranked AS (
            SELECT matched.*,lon,lat,radii,simulated,
                count(*) OVER (PARTITION BY region,lon,lat,radii,simulated) AS n,
                row_number() OVER (PARTITION BY region,lon,lat,radii,simulated
                                   ORDER BY occurred DESC,id) AS rn
            FROM matched LEFT JOIN report_geo ON id=report_id
        )
        SELECT * FROM ranked WHERE rn=1 ORDER BY occurred DESC,id
    """
    result: list[dict[str, Any]] = []
    for row in db.execute(sql, params):
        point = dict(row)
        del point["rn"]
        point["radii"] = json.loads(row["radii"] or "[]")
        point["simulated"] = bool(row["simulated"])
        result.append(point)
    return result
