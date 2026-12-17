"""DisasterRecord 聚合根：幂等入库、修订、删除与空间范围维护。"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Mapping, Sequence

from disaster_lifecycle_service.domain_aggregate.value_objects import (
    description,
    validate_geo,
)
from iam_audit_service.audit_collector.append_only import record as record_audit
from ingestion_service import codec
from mshd_shared.clock import now
from mshd_shared.database import Conflict, write_tx
from mshd_shared.schema import COLS

__all__ = [
    "Conflict",
    "attachment",
    "delete",
    "description",
    "get_geo",
    "get_record",
    "insert",
    "set_geo",
    "update_desc",
]


def insert(db: sqlite3.Connection, items: Sequence[Mapping[str, Any]]) -> int:
    """整批原子写入；任意一行校验失败或主键重复均回滚整批。"""
    if not items:
        raise ValueError("没有可写入的数据")
    with write_tx(db):
        for index, item in enumerate(items, 1):
            try:
                info: dict[str, Any] = codec.decode(item.get("id"), db)
                if (info["carrier"] == "0") != (item.get("payload") is None):
                    raise ValueError("非文字数据请使用文件接入")
                info.update(
                    desc=description(item.get("desc", "")),
                    received=now(),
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
        record_audit(db, "insert", items[0]["id"] if len(items) == 1 else None, len(items))
    return len(items)


def get_record(db: sqlite3.Connection, code: str) -> dict[str, Any] | None:
    """读取单条报送详情及其空间位置。"""
    row = db.execute("SELECT " + COLS + " FROM reports WHERE id=?", (code,)).fetchone()
    if row is None:
        return None
    return {**dict(row), "geo": get_geo(db, code)}


def attachment(db: sqlite3.Connection, code: str) -> sqlite3.Row | None:
    """读取原始媒体字节、MIME 与扩展名。"""
    return db.execute(
        "SELECT payload,mime,ext FROM reports WHERE id=? AND ext IS NOT NULL", (code,)
    ).fetchone()


def update_desc(db: sqlite3.Connection, code: str, desc: str | None) -> int:
    """修订指标说明；desc 为 None 时保持原值。调用方控制事务。"""
    return db.execute(
        "UPDATE reports SET desc=COALESCE(?,desc) WHERE id=?",
        (desc, code),
    ).rowcount


def delete(db: sqlite3.Connection, code: str) -> int:
    """永久删除记录与附件。调用方控制事务。"""
    return db.execute("DELETE FROM reports WHERE id=?", (code,)).rowcount


def set_geo(
    db: sqlite3.Connection, code: str, geo: Any, simulated: bool = False
) -> None:
    """由调用方控制事务。校验并写入可选 WGS84 坐标与最多三层递增半径。"""
    if geo is None:
        db.execute("DELETE FROM report_geo WHERE report_id=?", (code,))
        return
    lon, lat, radii = validate_geo(geo)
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
