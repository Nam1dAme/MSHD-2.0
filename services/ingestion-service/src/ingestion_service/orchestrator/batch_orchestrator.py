"""接入编排：连接器/解析器 → 解码校验 → 灾情核心治理入库 → 批次与错误报告。

支持两种策略：
- abort（默认）：整批原子写入，任一行失败则全部回滚，并生成失败批次错误报告；
- continue（form 字段 on_error=continue/partial）：部分成功，逐行隔离异常并生成结构化错误报告。
拆分为独立微服务后，此处的同步入库步骤由发布 DisasterDecodedEvent 至事件总线替代。
"""

from __future__ import annotations

import re
import sqlite3
from typing import Any, Mapping, Sequence

from disaster_lifecycle_service.domain_aggregate.disaster_record import (
    insert,
    insert_partial,
)
from mshd_shared.database import write_tx

from ingestion_service.batch_report.error_catalog import classify_message
from ingestion_service.batch_report.report_builder import (
    get_batch,
    new_batch_id,
    save_batch,
)
from ingestion_service.connectors.file_upload import MediaUploadError, collect_uploads

_LINE_RE = re.compile(r"^第 (\d+) 条（行）(.*)$", re.S)


def _strategy(form: Mapping[str, Any]) -> str:
    value = str(form.get("on_error", "")).strip().lower()
    return "continue" if value in ("continue", "partial", "1", "true") else "abort"


def _filenames(files: Sequence[Any]) -> str | None:
    names = [str(getattr(f, "filename", "") or "") for f in files]
    names = [name for name in names if name]
    return "；".join(names) if names else None


def _report_url(batch_id: str) -> str:
    return f"/api/import/batches/{batch_id}/report"


def _attach_report(exc: ValueError, batch_id: str, info: Mapping[str, str]) -> None:
    """把批次定位信息挂到异常上，网关错误响应会附带这些字段。"""
    exc.report = {  # type: ignore[attr-defined]
        "batch_id": batch_id,
        "error_code": info["error_code"],
        "suggestion": info["suggestion"],
        "report_url": _report_url(batch_id),
    }


def ingest_text(db: sqlite3.Connection, data: dict[str, Any]) -> int:
    """接入单条文字报送及可选空间范围。"""
    return insert(
        db,
        [dict(id=data.get("id"), desc=data.get("desc", ""), geo=data.get("geo"))],
    )


def ingest_upload(
    db: sqlite3.Connection, files: Sequence[Any], form: Mapping[str, Any]
) -> dict[str, Any]:
    """处理批量上传并始终落库批次状态与错误明细。"""
    strategy = _strategy(form)
    partial = strategy == "continue"
    mode = str(form.get("mode") or "sheet")
    filename = _filenames(files)
    batch_id = new_batch_id()
    try:
        items, parse_errors = collect_uploads(
            files, form.get("mode"), form.get("desc", ""), partial=partial
        )
    except ValueError as exc:
        info = classify_message(str(exc))
        target = exc.filename if isinstance(exc, MediaUploadError) else filename
        save_batch(
            db,
            batch_id=batch_id,
            source="upload",
            filename=filename,
            mode=mode,
            strategy=strategy,
            total=0,
            succeeded=0,
            failed=1,
            errors=[
                {
                    "line": exc.line if isinstance(exc, MediaUploadError) else None,
                    "target": target,
                    "error": str(exc),
                    "raw_value": target,
                    **info,
                }
            ],
        )
        _attach_report(exc, batch_id, info)
        raise

    if not partial:
        try:
            with write_tx(db):
                inserted = insert(db, items)
                summary = save_batch(
                    db,
                    batch_id=batch_id,
                    source="upload",
                    filename=filename,
                    mode=mode,
                    strategy=strategy,
                    total=len(items),
                    succeeded=inserted,
                    failed=0,
                )
        except ValueError as exc:
            match = _LINE_RE.match(str(exc))
            line = int(match.group(1)) if match else None
            inner = match.group(2) if match else str(exc)
            # 表头、空行不会进入 items。严格模式只需匹配一次原始行号。
            target = next(
                (item["id"] for item in items if line is not None and item.get("line") == line),
                None,
            )
            info = classify_message(inner)
            save_batch(
                db,
                batch_id=batch_id,
                source="upload",
                filename=filename,
                mode=mode,
                strategy=strategy,
                total=len(items),
                succeeded=0,
                failed=1,
                errors=[
                    {
                        "line": line,
                        "target": None if target is None else str(target),
                        "error": inner,
                        "raw_value": target,
                        **info,
                    }
                ],
            )
            _attach_report(exc, batch_id, info)
            raise
        return {
            "inserted": inserted,
            "failed": 0,
            "batch_id": batch_id,
            "status": summary["status"],
            "report_url": _report_url(batch_id),
        }

    raw_errors = list(parse_errors)
    succeeded = 0
    with write_tx(db):
        if items:
            succeeded, row_errors = insert_partial(db, items)
            raw_errors.extend(row_errors)
        total = len(items) + len(parse_errors)
        failed = len(raw_errors)
        summary = save_batch(
            db,
            batch_id=batch_id,
            source="upload",
            filename=filename,
            mode=mode,
            strategy=strategy,
            total=total,
            succeeded=succeeded,
            failed=failed,
            errors=raw_errors,
        )
    batch = get_batch(db, batch_id) or {"errors": []}
    return {
        "inserted": succeeded,
        "failed": failed,
        "batch_id": batch_id,
        "status": summary["status"],
        "total": total,
        "errors": batch["errors"],
        "report_url": _report_url(batch_id),
    }
