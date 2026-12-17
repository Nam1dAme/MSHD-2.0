"""审计日志追加写与受权只读检索。

单进程部署时由业务服务同步调用；拆分为独立服务后由事件总线消费者批量落库。
"""

from __future__ import annotations

import sqlite3

from mshd_shared.clock import now


def record(
    db: sqlite3.Connection, action: str, target: str | None, amount: int
) -> None:
    """追加一条审计记录，由外层事务统一提交。"""
    db.execute(
        "INSERT INTO audit(action,target,amount,stamp) VALUES(?,?,?,?)",
        (action, target, amount, now()),
    )


def recent(db: sqlite3.Connection, limit: int = 100) -> list[dict]:
    """返回最近的操作审计记录。"""
    rows = db.execute("SELECT * FROM audit ORDER BY seq DESC LIMIT ?", (limit,))
    return [dict(row) for row in rows]
