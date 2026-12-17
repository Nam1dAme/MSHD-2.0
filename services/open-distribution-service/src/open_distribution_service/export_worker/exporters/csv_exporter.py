"""CsvExporter：导出带 UTF-8 BOM 的 CSV，并对潜在公式前缀做安全转义。"""

from __future__ import annotations

import csv
import io
import re
from typing import Any, Iterable, Mapping

NUMERIC_NEG = re.compile(r"^-\d+(?:\.\d+)?(?:\s*\S*)?$")


def export(records: Iterable[Mapping[str, Any]]) -> bytes:
    """生成 UTF-8 BOM 的 CSV 字节串，防止表格公式注入并保留负数值。"""
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(
        [
            "id",
            "desc",
            "location",
            "date",
            "origin",
            "carrier",
            "category",
            "subtype",
            "metric",
            "received",
            "ext",
        ]
    )
    for r in records:
        desc = str(r["desc"])
        stripped = desc.lstrip()
        if stripped.startswith(("=", "+", "@")) or (
            stripped.startswith("-") and not NUMERIC_NEG.match(stripped)
        ):
            desc = "'" + desc
        writer.writerow(
            [
                r["id"],
                desc,
                *[
                    r[k]
                    for k in (
                        "location",
                        "occurred",
                        "origin",
                        "form",
                        "kind",
                        "subtype",
                        "metric",
                        "received",
                        "ext",
                    )
                ],
            ]
        )
    return stream.getvalue().encode("utf-8-sig")
