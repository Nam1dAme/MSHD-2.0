"""接入编排：连接器/解析器 → 解码校验 → 灾情核心治理入库。

拆分为独立微服务后，此处的同步入库步骤由“发布 DisasterDecodedEvent 至事件总线”替代；
原型阶段保留同一进程内调用，行为与响应格式不变。
"""

from __future__ import annotations

import sqlite3
from typing import Any, Mapping, Sequence

from disaster_lifecycle_service.domain_aggregate.disaster_record import insert
from ingestion_service.connectors.file_upload import collect_uploads


def ingest_upload(
    db: sqlite3.Connection, files: Sequence[Any], form: Mapping[str, Any]
) -> int:
    """批量导入电子表格（CSV/XLS/XLSX）或命名多媒体附件。"""
    items = collect_uploads(files, form.get("mode"), form.get("desc", ""))
    return insert(db, items)


def ingest_text(db: sqlite3.Connection, data: dict[str, Any]) -> int:
    """接入单条文字报送及可选空间范围。"""
    return insert(
        db,
        [dict(id=data.get("id"), desc=data.get("desc", ""), geo=data.get("geo"))],
    )
