"""持久化存储、条件检索、空间范围聚合与生命周期淘汰。"""

from __future__ import annotations

import contextlib
import json
import math
import sqlite3
import time
from datetime import date
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence

from mshd.codec import BOOK, decode
from mshd.config import (
    MAX_DESC,
    MIN_AUDIT_RETENTION_DAYS,
    SCHEMA_PATH,
    regions_db_path,
)

# 列表只查元数据。大附件按 ID 单独读取，减少分页与汇总时的内存占用。
COLS = (
    "id,region,province,location,occurred,source,source_group,origin,"
    "carrier,form,category,kind,subtype,metric,desc,received,ext,mime"
)


class Conflict(ValueError):
    """主键冲突异常（HTTP 409）。"""


@contextlib.contextmanager
def write_tx(db: sqlite3.Connection) -> Iterator[None]:
    """使用 BEGIN IMMEDIATE 获取写锁，避免并发升级写锁触发瞬时 SQLITE_BUSY。"""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


def connect(path: Path | str) -> sqlite3.Connection:
    """连接可写业务库并挂载只读区划库（geo）。"""
    target = Path(path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(
        target.as_uri() + "?mode=rwc",
        timeout=10,
        uri=True,
        isolation_level=None,
    )
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA busy_timeout=10000")
    db.execute("PRAGMA foreign_keys=ON")
    db.execute(
        "ATTACH DATABASE ? AS geo",
        (regions_db_path().as_uri() + "?mode=ro&immutable=1",),
    )
    return db


def init(path: Path | str) -> None:
    """首次运行时建表和索引，已有业务库重复启动时保留原记录。"""
    db = connect(path)
    try:
        db.execute("PRAGMA main.auto_vacuum=INCREMENTAL")
        db.execute("PRAGMA main.journal_mode=WAL")
        db.executescript(SCHEMA_PATH.read_text(encoding="utf8"))
    finally:
        db.close()


def log(db: sqlite3.Connection, action: str, target: str | None, count: int) -> None:
    """记录审计日志，由外层事务统一提交。"""
    db.execute(
        "INSERT INTO audit(action,target,amount,stamp) VALUES(?,?,?,?)",
        (action, target, count, int(time.time())),
    )


def description(value: Any) -> str:
    """校验指标描述文本，允许空字符串，拒绝空字符与超长输入。"""
    if not isinstance(value, str) or len(value) > MAX_DESC or "\x00" in value:
        raise ValueError(f"指标描述应为 0 至 {MAX_DESC} 字文本")
    return value.strip()


def insert(db: sqlite3.Connection, items: Sequence[Mapping[str, Any]]) -> int:
    """整批原子写入；任意一行校验失败或主键重复均回滚整批。"""
    if not items:
        raise ValueError("没有可写入的数据")
    with write_tx(db):
        for index, item in enumerate(items, 1):
            try:
                info: dict[str, Any] = decode(item.get("id"), db)
                if (info["carrier"] == "0") != (item.get("payload") is None):
                    raise ValueError("非文字数据请使用文件接入")
                info.update(
                    desc=description(item.get("desc", "")),
                    received=int(time.time()),
                    ext=item.get("ext"),
                    mime=item.get("mime"),
                    payload=item.get("payload"),
                )
                fields = COLS + ",payload"
                db.execute(
                    f"INSERT INTO reports({fields}) VALUES({','.join(':' + k for k in fields.split(','))})",
                    info,
                )
                if item.get("geo") is not None:
                    set_geo(db, info["id"], item["geo"], bool(item.get("simulated", False)))
            except sqlite3.IntegrityError as exc:
                raise Conflict(
                    f"第 {item.get('line', index)} 条（行）ID 重复，整批未写入"
                ) from exc
            except ValueError as exc:
                raise ValueError(f"第 {item.get('line', index)} 条（行）{exc}") from exc
        log(db, "insert", items[0]["id"] if len(items) == 1 else None, len(items))
    return len(items)


def expire(db: sqlite3.Connection, days: int) -> int:
    """按入库时间淘汰超期记录并裁剪旧审计日志，删除后触发增量空间回收。"""
    with write_tx(db):
        n = db.execute(
            "DELETE FROM reports WHERE received<=?", (int(time.time()) - 86400 * days,)
        ).rowcount
        if n:
            log(db, "expire", None, n)
        db.execute(
            "DELETE FROM audit WHERE stamp<=?",
            (int(time.time()) - 86400 * max(days, MIN_AUDIT_RETENTION_DAYS),),
        )
    if n:
        db.execute("PRAGMA main.incremental_vacuum")
    return n


def predicate(args: Mapping[str, Any]) -> tuple[str, list[Any]]:
    """为统计、分页与导出构造统一的参数化 WHERE 子句。"""
    conditions = ["1=1"]
    params: list[Any] = []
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
    return " FROM reports WHERE " + " AND ".join(conditions), params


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
            result["points"] = map_groups(db, where, params)
        return result
    finally:
        db.rollback()


def set_geo(
    db: sqlite3.Connection, code: str, geo: Any, simulated: bool = False
) -> None:
    """由调用方控制事务。校验并写入可选 WGS84 坐标与最多三层递增半径。"""
    if geo is None:
        db.execute("DELETE FROM report_geo WHERE report_id=?", (code,))
        return
    if not isinstance(geo, dict) or geo.keys() - {"lon", "lat", "radii"}:
        raise ValueError("位置仅接受 lon、lat 和 radii")
    lon, lat, radii = geo.get("lon"), geo.get("lat"), geo.get("radii", [])

    def number(x: Any) -> bool:
        return type(x) in (int, float) and -1000 <= x <= 1000 and math.isfinite(x)

    if not (number(lon) and -180 <= lon <= 180 and number(lat) and -85 <= lat <= 85):
        raise ValueError("经度应在 ±180° 内，纬度应在 ±85° 内")
    if not isinstance(radii, list) or len(radii) > 3 or not all(
        number(r) and r > (radii[i - 1] if i else 0) for i, r in enumerate(radii)
    ):
        raise ValueError("半径须为从小到大的正数，最多三层且不超过 1000 千米")
    db.execute(
        "INSERT OR REPLACE INTO report_geo VALUES (?,?,?,?,?)",
        (code, lon, lat, json.dumps([float(r) for r in radii]), int(simulated)),
    )


def get_geo(db: sqlite3.Connection, code: str) -> dict[str, Any] | None:
    """读取单条报送的空间坐标与半径范围。"""
    row = db.execute("SELECT * FROM report_geo WHERE report_id=?", (code,)).fetchone()
    if row:
        return dict(
            lon=row["lon"],
            lat=row["lat"],
            radii=json.loads(row["radii"]),
            simulated=bool(row["simulated"]),
        )
    return None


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
