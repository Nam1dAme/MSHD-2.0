"""SQLite 连接、写事务与版本化建表工具。

原型阶段各限界上下文共用同一 SQLite 文件，但每服务只通过自己的适配器读写；
该模块仅收敛连接参数，避免各处重复 PRAGMA 与 ATTACH 逻辑。
"""

from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path
from typing import Iterator, Sequence

from mshd_shared.config import regions_db_path


class Conflict(ValueError):
    """主键冲突异常（HTTP 409）。"""


@contextlib.contextmanager
def write_tx(db: sqlite3.Connection) -> Iterator[None]:
    """使用 BEGIN IMMEDIATE 获取写锁，避免并发升级写锁触发瞬时 SQLITE_BUSY。"""
    if db.in_transaction:
        db.execute("SAVEPOINT nested_write")
        try:
            yield
        except BaseException:
            db.execute("ROLLBACK TO SAVEPOINT nested_write")
            raise
        finally:
            db.execute("RELEASE SAVEPOINT nested_write")
        return
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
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


def init(path: Path | str, schema_paths: Sequence[Path]) -> None:
    """首次运行时执行各限界上下文的建表脚本，已有业务库重复启动时保留原记录。"""
    db = connect(path)
    try:
        db.execute("PRAGMA main.auto_vacuum=INCREMENTAL")
        db.execute("PRAGMA main.journal_mode=WAL")
        for schema in schema_paths:
            db.executescript(schema.read_text(encoding="utf8"))
    finally:
        db.close()
