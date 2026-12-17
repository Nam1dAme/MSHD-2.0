"""Persistence, query projection and lifecycle operations."""

import contextlib
import json
import math
import os
import sqlite3
import time
from datetime import date
from pathlib import Path
from codec import decode, BOOK

ROOT = Path(__file__).resolve().parent
# 列表只查元数据。大附件按 ID 单独读取，减少分页与汇总时的内存占用。
COLS = "id,region,province,location,occurred,source,source_group,origin,carrier,form,category,kind,subtype,metric,desc,received,ext,mime"
MAX_DESC = 2000


class Conflict(ValueError):
    pass


def regions_db_path():
    """允许通过 MSHD_REGIONS_DB 指定只读区划库路径。"""
    custom = os.getenv("MSHD_REGIONS_DB", "").strip()
    return Path(custom).resolve() if custom else (ROOT / "data/regions.db").resolve()


@contextlib.contextmanager
def write_tx(db):
    """使用 BEGIN IMMEDIATE 获取写锁，避免并发升级写锁触发瞬时 SQLITE_BUSY。"""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


# 业务库可写。区划库按只读静态文件挂载，运行期间不能原地替换。
def connect(path):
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


# 首次运行时建表和索引，已有业务库重复启动时保留原记录。
def init(path):
    db = connect(path)
    try:
        db.execute("PRAGMA main.auto_vacuum=INCREMENTAL")
        db.execute("PRAGMA main.journal_mode=WAL")
        db.executescript((ROOT / "schema.sql").read_text(encoding="utf8"))
    finally:
        db.close()


# 由外层事务统一提交，避免业务操作回滚后留下成功日志。
def log(db, action, target, count):
    db.execute(
        "INSERT INTO audit(action,target,amount,stamp) VALUES(?,?,?,?)",
        (action, target, count, int(time.time())),
    )


# 允许说明暂缺，拒绝空字符和超过上限的文本。
def description(value):
    if not isinstance(value, str) or len(value) > MAX_DESC or "\x00" in value:
        raise ValueError("指标描述应为 0 至 2000 字文本")
    return value.strip()


# 整批只提交一次。任意一行失败都会离开事务并回滚已写入的行。
def insert(db, items):
    if not items:
        raise ValueError("没有可写入的数据")
    with write_tx(db):
        for index, item in enumerate(items, 1):
            try:
                info = decode(item.get("id"), db)
                if (info["carrier"] == "0") != (item.get("payload") is None):
                    raise ValueError("非文字数据请使用文件接入")
                info.update(
                    desc=description(item.get("desc", "")),
                    received=int(time.time()),
                    ext=item.get("ext"),
                    mime=item.get("mime"),
                    payload=item.get("payload"),
                )
                # 列名来自固定清单，所有输入值通过命名参数绑定。
                fields = COLS + ",payload"
                db.execute(
                    f"INSERT INTO reports({fields}) VALUES({','.join(':' + k for k in fields.split(','))})",
                    info,
                )
                if item.get("geo") is not None:
                    set_geo(db, info["id"], item["geo"], item.get("simulated", False))
            # 让主键约束裁决并发冲突。表格错误优先报告原始行号。
            except sqlite3.IntegrityError as exc:
                raise Conflict(
                    f"第 {item.get('line', index)} 条（行）ID 重复，整批未写入"
                ) from exc
            except ValueError as exc:
                raise ValueError(f"第 {item.get('line', index)} 条（行）{exc}") from exc
        log(db, "insert", items[0]["id"] if len(items) == 1 else None, len(items))
    return len(items)


# 按入库秒数判断有效期，恰好到期也删除。震情发生时间不影响留存。
def expire(db, days):
    with write_tx(db):
        n = db.execute(
            "DELETE FROM reports WHERE received<=?", (int(time.time()) - 86400 * days,)
        ).rowcount
        if n:
            log(db, "expire", None, n)
        # 日志至少保留 90 天，便于追查已经清理的批次。
        db.execute(
            "DELETE FROM audit WHERE stamp<=?", (int(time.time()) - 86400 * max(days, 90),)
        )
    if n:
        db.execute("PRAGMA main.incremental_vacuum")
    return n


# 为统计、分页与导出拼出同一组条件。表单值只进入参数列表。
def predicate(args):
    conditions = ["1=1"]
    params = []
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
    q = args.get("q", "").strip()
    # 关键词只需命中一列，日期、来源等条件仍须同时满足。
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


# 导出返回游标。列表返回汇总、分组结果和当前页，并确保关闭只读快照事务。
def search(db, args, all_rows=False):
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
    # 固定读快照，避免两次查询之间有新报送导致计数与明细不符；完成后显式释放。
    db.execute("BEGIN")
    try:
        summary = db.execute(
            "SELECT count(*) total,count(distinct substr(id,1,26)) events,"
            "count(distinct province) provinces,count(ext) files" + where,
            params,
        ).fetchone()

        # 分组列和排序表达式由下方调用点固定，不能直接传入用户参数。
        def groups(field, order="n DESC", limit=10):
            sql = (
                f"SELECT {field} label,count(*) n"
                + where
                + f" GROUP BY label ORDER BY {order},label LIMIT {limit}"
            )
            return [dict(r) for r in db.execute(sql, params)]

        rows = db.execute(query + " LIMIT ? OFFSET ?", params + [size, (page - 1) * size])
        result = dict(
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


def set_geo(db, code, geo, simulated=False):
    """由调用方控制事务。只允许明确报送的数值，不从灾情描述猜测半径。"""
    if geo is None:
        db.execute("DELETE FROM report_geo WHERE report_id=?", (code,))
        return
    if not isinstance(geo, dict) or geo.keys() - {"lon", "lat", "radii"}:
        raise ValueError("位置仅接受 lon、lat 和 radii")
    lon, lat, radii = geo.get("lon"), geo.get("lat"), geo.get("radii", [])

    def number(x):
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


def get_geo(db, code):
    row = db.execute("SELECT * FROM report_geo WHERE report_id=?", (code,)).fetchone()
    if row:
        return dict(lon=row["lon"], lat=row["lat"], radii=json.loads(row["radii"]),
                    simulated=bool(row["simulated"]))


def map_groups(db, where, params):
    """对全部命中记录分组。每组带最新一条的编号，避免翻页时标记改变。"""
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
    groups = []
    for row in db.execute(sql, params):
        point = dict(row)
        del point["rn"]
        point["radii"] = json.loads(row["radii"] or "[]")
        point["simulated"] = bool(row["simulated"])
        groups.append(point)
    return groups
