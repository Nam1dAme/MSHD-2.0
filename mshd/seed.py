"""确定性模拟演示数据装载，仅用于 --demo 独立演示库。"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from disaster_lifecycle_service.domain_aggregate.disaster_record import insert
from ingestion_service.parsers.media import media
from mshd_shared.config import SAMPLES_DIR
from mshd_shared.database import connect

SAMPLE = "632626200206202105220204001010302001"
SAMPLES = SAMPLES_DIR


def load(path: Path | str) -> None:
    """若演示库已有审计记录则直接返回，避免重启覆盖演练过程。"""
    db = connect(path)
    try:
        if db.execute("SELECT 1 FROM audit LIMIT 1").fetchone():
            return
        regions = [
            "632626200206",
            "513201100002",
            "530102001001",
            "620102001001",
            "632626200206",
            "540102002001",
            "610102001001",
            "513201100002",
        ]
        sources = ["101", "100", "180", "201", "204", "202", "120", "300", "203"]
        indicators = [
            ("302001", "500 平方米"),
            ("202001", "2 人"),
            ("401002", "城区北段"),
            ("101003", "4.2 级"),
            ("504002", "村道旁 20 米"),
            ("301002", "36 平方米"),
            ("405001", "1 处"),
            ("101004", "12 千米"),
            ("502003", "轻微"),
            ("303003", "轻微"),
            ("402001", "3 处"),
        ]
        items: list[dict[str, Any]] = []
        for day, n in enumerate([3, 5, 4, 8, 6, 10, 7, 12, 8, 4, 7, 6, 9, 5]):
            for j in range(n):
                moment = datetime(2021, 5, 22, 2, 4) - timedelta(days=day, hours=j // 3)
                prefix = regions[(day + j // 3) % 8] + moment.strftime("%Y%m%d%H%M%S")
                suffix, desc = indicators[(day * 3 + j) % len(indicators)]
                items.append(
                    dict(id=prefix + sources[(j + day) % 9] + "0" + suffix, desc=desc)
                )
        for f in sorted(SAMPLES.iterdir(), key=lambda p: p.name):
            if len(f.stem) == 36 and f.stem.startswith(SAMPLE[:26]):
                items.append(media(f.name, f.read_bytes(), "演示素材"))
        examples = {
            "632626": (98.21, 34.91, [15, 40, 80]),
            "513201": (102.21, 31.91, [8, 20, 35]),
            "530102": (102.70, 25.04, [3, 10, 24]),
            "620102": (103.82, 36.06, [6, 15, 30]),
            "540102": (91.14, 29.65, [12, 28, 50]),
            "610102": (108.96, 34.27, [5, 12, 25]),
        }
        for item in items:
            lon, lat, radii = examples[item["id"][:6]]
            item.update(geo=dict(lon=lon, lat=lat, radii=radii), simulated=True)
        insert(db, items)
    finally:
        db.close()
