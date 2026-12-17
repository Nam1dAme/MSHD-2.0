"""构建课堂离线底图。输入和许可见 static/map-sources.txt。运行时无需 pyshp。"""

import csv
import json
from pathlib import Path

import shapefile

ROOT = Path(__file__).resolve().parents[1]


def main(source_dir=None):
    source = Path(source_dir) if source_dir else ROOT / "tmp"
    csv.field_size_limit(50_000_000)
    data = dict(
        centers={},
        provinces=[],
        districts=[],
        cities=[],
        water=[],
        roads=[],
        lakes=[],
        rivers=[],
    )

    def line(key, points, step):
        # 稀疏化相邻点。保留首尾，按独立线段存储以便视口剔除。
        if len(points) < 2:
            return
        out = []
        for x, y in points:
            if not out or max(abs(x - out[-2]), abs(y - out[-1])) >= step:
                out.extend((round(x, 4), round(y, 4)))
        tail = [round(points[-1][0], 4), round(points[-1][1], 4)]
        if out[-2:] != tail:
            out.extend(tail)
        if len(out) >= 4:
            data[key].append(out)

    with (source / "ok_geo.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            code = row["id"]
            if row["geo"] != "EMPTY" and len(code) in (2, 4, 6):
                x, y = map(float, row["geo"].split())
                data["centers"][code] = [row["name"], x, y]
            if row["polygon"] == "EMPTY":
                continue
            for poly in row["polygon"].split(";"):
                points = [tuple(map(float, s.split())) for s in poly.split(",")]
                level = int(row["deep"])
                line(
                    ["provinces", "cities", "districts"][level],
                    points,
                    [0.035, 0.02, 0.03][level],
                )

    for key, name in [
        ("lakes", "lakes"),
        ("rivers", "rivers_lake_centerlines"),
        ("roads", "roads"),
    ]:
        with shapefile.Reader(str(source / (name + ".zip"))) as layer:
            for shape in layer.iterShapes():
                a, b, c, d = shape.bbox
                if a > 137 or b > 55 or c < 72 or d < 16:
                    continue
                if key in ("rivers", "lakes"):
                    label = layer.record(shape.oid)["name_zh"]
                    if label:
                        anchors = (
                            [((a + c) / 2, (b + d) / 2)]
                            if key == "lakes"
                            else shape.points[::60]
                        )
                        for x, y in anchors:
                            data["water"].append([label, round(x, 4), round(y, 4)])
                ends = list(shape.parts) + [len(shape.points)]
                for start, end in zip(ends, ends[1:]):
                    line(key, shape.points[start:end], 0.009)

    print({k: len(v) for k, v in data.items()})
    (ROOT / "static/atlas.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )


if __name__ == "__main__":
    main()
