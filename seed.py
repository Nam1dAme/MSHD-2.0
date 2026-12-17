"""Deterministic, fictional demonstration fixtures."""

from datetime import datetime, timedelta
from pathlib import Path
import store
import ingest

SAMPLE = "632626200206202105220204001010302001"
SAMPLES = Path(__file__).resolve().parent / "samples"


# 演示库已记录操作时直接返回，避免重启覆盖用户演示过程。
def load(path):
    db = store.connect(path)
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
        items = []
        # 同一时间和地点可以有多份报送。固定数量和顺序使统计用例可重复。
        for day, n in enumerate([3, 5, 4, 8, 6, 10, 7, 12, 8, 4, 7, 6, 9, 5]):
            for j in range(n):
                time = datetime(2021, 5, 22, 2, 4) - timedelta(days=day, hours=j // 3)
                prefix = regions[(day + j // 3) % 8] + time.strftime("%Y%m%d%H%M%S")
                suffix, desc = indicators[(day * 3 + j) % len(indicators)]
                items.append(
                    dict(id=prefix + sources[(j + day) % 9] + "0" + suffix, desc=desc)
                )
        # 只预置青海附件，另一组样例留给用户手动导入；按文件名排序以保证确定性。
        for f in sorted(SAMPLES.iterdir(), key=lambda p: p.name):
            if len(f.stem) == 36 and f.stem.startswith(SAMPLE[:26]):
                items.append(ingest.media(f.name, f.read_bytes(), "演示素材"))
        # 仅给本批合成报送附加练习位置和半径，不把模拟值写入正式或历史库。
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
        store.insert(db, items)
    finally:
        db.close()
