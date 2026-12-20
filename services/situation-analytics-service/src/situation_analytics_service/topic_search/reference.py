"""Query source snapshots independently of the 36-digit report registry."""

import csv
import json
from datetime import date
from functools import lru_cache
from math import isfinite
from urllib.parse import quote

from mshd_shared.config import DATA_DIR, ROOT

COLLECTIONS = {"汶川2008": "wenchuan", "玛多2021": "maduo"}
FIELDS = {
    "catalog": ("id", "place", "magType", "net", "locationSource", "magSource"),
    "loss": ("observation_id", "area_as_reported", "metric", "unit_as_reported", "attribution", "reason"),
}
TIME_FIELDS = {"catalog": "time", "loss": "as_of_local"}
PAGE_SIZE = 20


@lru_cache(maxsize=1)
def snapshots():
    directory = DATA_DIR / "reference"
    metadata = json.loads((directory / "usgs-sources.json").read_text(encoding="utf-8"))
    with (directory / "usgs-catalog.csv").open(newline="", encoding="utf-8") as source:
        catalog = [
            {
                **row,
                **metadata[row["collection"]],
                "source_url": f"https://earthquake.usgs.gov/earthquakes/eventpage/{quote(row['id'], safe='')}/executive",
            }
            for row in csv.DictReader(source)
        ]
    review = ROOT / "docs" / "baseline" / "B-unmapped-disaster-observations.csv"
    with review.open(newline="", encoding="utf-8-sig") as source:
        loss = [
            {**row, "collection": COLLECTIONS[row["earthquake"]]}
            for row in csv.DictReader(source)
        ]
    if any(row["business_code"] for row in loss):
        raise ValueError("已编码记录不能出现在待映射资料中")
    return {
        "catalog": sorted(catalog, key=lambda row: (row["time"], row["id"]), reverse=True),
        "loss": loss,
    }


def query_date(raw):
    if not raw:
        return ""
    try:
        parsed = date.fromisoformat(raw)
        if len(raw) != 10 or parsed.isoformat() != raw:
            raise ValueError
    except ValueError:
        raise ValueError("日期格式应为 YYYY-MM-DD") from None
    return raw


def search_reference(args):
    dataset = args.get("dataset", "catalog")
    collection = args.get("collection", "")
    if dataset not in FIELDS or (collection and collection not in COLLECTIONS.values()):
        raise ValueError("资料类型或资料来源范围无效")
    keyword = args.get("q", "").strip().casefold()
    if len(keyword) > 100:
        raise ValueError("关键词最长 100 字")
    start = query_date(args.get("start", ""))
    end = query_date(args.get("end", ""))
    if start and end and end < start:
        raise ValueError("起始日期不能晚于结束日期")
    try:
        page = int(args.get("page", "1"))
        raw_magnitude = args.get("min_mag", "")
        min_mag = float(raw_magnitude) if raw_magnitude else None
    except ValueError:
        raise ValueError("页码应为整数，最低震级应为数字") from None
    if not 1 <= page <= 10**8:
        raise ValueError("页码超出范围")
    if min_mag is not None and (dataset != "catalog" or not isfinite(min_mag)):
        raise ValueError("最低震级只用于 USGS 目录，且须为有限数字")

    data = snapshots()
    matches = []
    for row in data[dataset]:
        if collection and row["collection"] != collection:
            continue
        if keyword and not any(keyword in row[field].casefold() for field in FIELDS[dataset]):
            continue
        day = row[TIME_FIELDS[dataset]][:10]
        if (start or end) and (not day or (start and day < start) or (end and day > end)):
            continue
        if min_mag is not None and (not row["mag"] or float(row["mag"]) < min_mag):
            continue
        matches.append(row)
    offset = (page - 1) * PAGE_SIZE
    return {
        "totals": {key: len(rows) for key, rows in data.items()},
        "total": len(matches),
        "page": page,
        "size": PAGE_SIZE,
        "items": matches[offset:offset + PAGE_SIZE],
    }
