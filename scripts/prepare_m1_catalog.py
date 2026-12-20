"""Prepare traceable text import files for the two reviewed USGS mainshocks."""

import argparse
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from openpyxl import Workbook


SAMPLES = (
    ("汶川2008", "usgs_wenchuan_2008_2009.csv", "usp000g650", "513221", "汶川县",
     "国务院批转国务院抗震救灾总指挥部*.html",
     "https://www.mee.gov.cn/zcwj/gwywj/201811/t20181129_676448.shtml"),
    ("玛多2021", "usgs_maduo_2021_2022.csv", "us7000e54r", "632626", "玛多县",
     "应急管理部发布青海玛多7.4级地震烈度图*.html",
     "https://www.mem.gov.cn/xw/yjglbgzdt/202105/t20210528_386251.shtml"),
)
BEIJING = timezone(timedelta(hours=8))


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(source_dir, output_dir):
    book = Workbook()
    sheet = book.active
    sheet.title = "USGS主震"
    sheet.append(["id", "description"])
    manifest = []
    for event, filename, event_id, county, name, official_glob, official_url in SAMPLES:
        path = source_dir / filename
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = [row for row in csv.DictReader(stream) if row["id"] == event_id]
        if len(rows) != 1 or rows[0]["type"] != "earthquake":
            raise ValueError(f"Expected exactly one earthquake with USGS ID {event_id}")
        row = rows[0]
        official, = source_dir.glob(official_glob)
        if name not in official.read_text(encoding="utf-8"):
            raise ValueError(f"Missing county in the official source for {event}")
        utc = datetime.fromisoformat(row["time"])
        if utc.utcoffset() != timedelta(0):
            raise ValueError(f"Expected UTC origin time for {event_id}")
        local = utc.astimezone(BEIJING)
        ts = local.strftime("%Y%m%d%H%M%S")
        if not all(Decimal(row[field]).is_finite() for field in ("mag", "depth")) or not row["magType"]:
            raise ValueError(f"Incomplete magnitude or depth for {event_id}")
        url = f"https://earthquake.usgs.gov/earthquakes/eventpage/{event_id}/executive"
        catalog_hash = sha256(path)
        official_hash = sha256(official)
        for metric, raw, unit in (
            ("101002", row["time"], "UTC"),
            ("101003", row["mag"], row["magType"]),
            ("101004", row["depth"], "km"),
        ):
            code = county + "000000" + ts + "3000" + metric
            description = (
                f"{event}｜USGS {event_id}｜{raw} {unit}\n"
                f"原始震发时间：{row['time']}。编码使用北京时间整秒。\n"
                f"事件地区：{name}（县级范围）。区划出处：{official_url}\n"
                f"观测出处：{url}\n原始目录 SHA-256：{catalog_hash}"
            )
            sheet.append([code, description])
            manifest.append({
                "id": code,
                "event": event,
                "source": "USGS",
                "original_record_id": event_id,
                "source_url": url,
                "source_file": filename,
                "source_sha256": catalog_hash,
                "source_updated_at": row["updated"],
                "origin_time_utc": row["time"],
                "origin_time_beijing": local.isoformat(),
                "county_scope": name,
                "county_source_url": official_url,
                "county_source_sha256": official_hash,
                "metric": metric,
                "original_value": raw,
                "unit_or_scale": unit,
                "transform_version": "m1-catalog-v1",
                "is_test_fixture": False,
            })
    output_dir.mkdir(parents=True, exist_ok=False)
    book.save(output_dir / "m1-mainshocks.xlsx")
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return len(manifest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    print(f"Prepared {prepare(args.source_dir, args.output_dir)} real text records")
