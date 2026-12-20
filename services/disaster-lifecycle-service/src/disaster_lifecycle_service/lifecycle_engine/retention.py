"""按入库时间将到期记录标记为失效。"""

from __future__ import annotations

import sqlite3

from disaster_lifecycle_service.domain_aggregate.disaster_record import get_record
from disaster_lifecycle_service.lifecycle_engine.history import transition
from iam_audit_service.audit_collector.append_only import record as record_audit
from mshd_shared.clock import now
from mshd_shared.database import write_tx


def expire(db: sqlite3.Connection, days: int) -> int:
    """只处理有效记录，保留附件、地理信息、历史和日志。"""
    with write_tx(db):
        ids = db.execute(
            "SELECT id FROM reports_with_status WHERE received<=? AND status='active'",
            (now() - 86400 * days,),
        ).fetchall()
        for row in ids:
            transition(db, get_record(db, row["id"]), "expired")
        n = len(ids)
        if n:
            record_audit(db, "mark_expired", None, n)
    return n
