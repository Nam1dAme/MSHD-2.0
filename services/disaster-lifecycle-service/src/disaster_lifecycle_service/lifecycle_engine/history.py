"""在同一写事务内保留修订前的记录和状态。"""

import json
import sqlite3

from disaster_lifecycle_service.domain_aggregate.disaster_record import get_record
from mshd_shared.clock import now

STATUSES = ("active", "expired", "archived")


def parse_status(status: str) -> str:
    if status not in STATUSES:
        raise ValueError("状态应为 active、expired 或 archived")
    return status


def preserve(db: sqlite3.Connection, row: dict, reason: str) -> None:
    db.execute(
        "INSERT INTO report_history(report_id,version,changed_at,reason,snapshot) "
        "VALUES (?,(SELECT COALESCE(MAX(version),0)+1 FROM report_history WHERE report_id=?),?,?,?)",
        (row["id"], row["id"], now(), reason, json.dumps(row, ensure_ascii=False)),
    )


def transition(db: sqlite3.Connection, row: dict, status: str) -> None:
    preserve(db, row, "expire" if status == "expired" else "archive")
    db.execute(
        "INSERT INTO report_state(report_id,status) VALUES (?,?) "
        "ON CONFLICT(report_id) DO UPDATE SET status=excluded.status",
        (row["id"], status),
    )


def history(db: sqlite3.Connection, code: str) -> dict | None:
    current = get_record(db, code, status=None)
    if current is None:
        return None
    versions = [
        dict(version=row["version"], changed_at=row["changed_at"], reason=row["reason"],
             record=json.loads(row["snapshot"]))
        for row in db.execute(
            "SELECT version,changed_at,reason,snapshot FROM report_history WHERE report_id=? ORDER BY version",
            (code,),
        )
    ]
    return dict(current=current, version=len(versions) + 1, history=versions)
