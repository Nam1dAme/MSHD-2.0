"""生命周期时效淘汰：按保存天数清理旧记录并裁剪过期审计日志。"""

from __future__ import annotations

import sqlite3

from iam_audit_service.audit_collector.append_only import record as record_audit
from mshd_shared.clock import now
from mshd_shared.config import MIN_AUDIT_RETENTION_DAYS
from mshd_shared.database import write_tx


def expire(db: sqlite3.Connection, days: int) -> int:
    """按入库时间淘汰超期记录并裁剪旧审计日志，删除后触发增量空间回收。"""
    with write_tx(db):
        n = db.execute(
            "DELETE FROM reports WHERE received<=?", (now() - 86400 * days,)
        ).rowcount
        if n:
            record_audit(db, "expire", None, n)
        db.execute(
            "DELETE FROM audit WHERE stamp<=?",
            (now() - 86400 * max(days, MIN_AUDIT_RETENTION_DAYS),),
        )
    if n:
        db.execute("PRAGMA main.incremental_vacuum")
    return n
