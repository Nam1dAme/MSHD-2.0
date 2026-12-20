"""导入批次记录与错误明细的持久化读写。"""

from __future__ import annotations

import sqlite3
import uuid
from typing import Any, Mapping, Sequence

from ingestion_service.batch_report.error_catalog import classify_message
from mshd_shared.clock import now
from mshd_shared.database import write_tx

_BATCH_COLS = (
    "batch_id,source,filename,mode,strategy,status,total,succeeded,failed,created_at"
)
_ERROR_COLS = "line,target,error_code,field,message,suggestion,raw_value"


def new_batch_id() -> str:
    """生成接入批次号（16 位十六进制）。"""
    return "imp_" + uuid.uuid4().hex[:12]


def normalize_errors(raw_errors: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """补齐错误码、字段与修复建议，统一错误明细结构。"""
    result: list[dict[str, Any]] = []
    for raw in raw_errors:
        message = str(raw.get("error") or raw.get("message") or "")
        info = classify_message(message)
        result.append(
            {
                "line": raw.get("line"),
                "target": raw.get("target"),
                "error_code": raw.get("error_code") or info["error_code"],
                "field": raw.get("field") or info["field"],
                "message": message,
                "suggestion": raw.get("suggestion") or info["suggestion"],
                "raw_value": raw.get("raw_value", raw.get("raw")),
            }
        )
    return result


def _status(succeeded: int, failed: int) -> str:
    if failed == 0:
        return "success"
    return "failed" if succeeded == 0 else "partial"


def save_batch(
    db: sqlite3.Connection,
    *,
    batch_id: str | None = None,
    source: str,
    filename: str | None,
    mode: str,
    strategy: str,
    total: int,
    succeeded: int,
    failed: int,
    errors: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """在一个事务内保存批次摘要与全部错误明细。"""
    batch_id = batch_id or new_batch_id()
    items = normalize_errors(errors)
    status = _status(succeeded, failed)
    created_at = now()
    with write_tx(db):
        db.execute(
            f"INSERT INTO import_batch({_BATCH_COLS}) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                batch_id,
                source,
                filename,
                mode,
                strategy,
                status,
                total,
                succeeded,
                failed,
                created_at,
            ),
        )
        for item in items:
            db.execute(
                f"INSERT INTO import_error(batch_id,{_ERROR_COLS}) VALUES(?,?,?,?,?,?,?,?)",
                (
                    batch_id,
                    item["line"],
                    item["target"],
                    item["error_code"],
                    item["field"],
                    item["message"],
                    item["suggestion"],
                    None if item["raw_value"] is None else str(item["raw_value"]),
                ),
            )
    return {
        "batch_id": batch_id,
        "status": status,
        "total": total,
        "succeeded": succeeded,
        "failed": failed,
        "error_count": len(items),
    }


def get_batch(db: sqlite3.Connection, batch_id: str) -> dict[str, Any] | None:
    """读取单个批次摘要及全部错误明细。"""
    row = db.execute(
        f"SELECT {_BATCH_COLS} FROM import_batch WHERE batch_id=?", (batch_id,)
    ).fetchone()
    if row is None:
        return None
    batch = dict(row)
    batch["errors"] = [
        dict(error)
        for error in db.execute(
            f"SELECT {_ERROR_COLS} FROM import_error WHERE batch_id=? ORDER BY id",
            (batch_id,),
        )
    ]
    return batch


def list_batches(db: sqlite3.Connection, limit: int = 20) -> list[dict[str, Any]]:
    """按创建时间倒序返回最近的接入批次摘要。"""
    rows = db.execute(
        f"SELECT {_BATCH_COLS} FROM import_batch ORDER BY created_at DESC, batch_id DESC LIMIT ?",
        (limit,),
    )
    return [dict(row) for row in rows]
