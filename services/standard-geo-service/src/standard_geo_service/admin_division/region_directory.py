"""五级行政区划只读检索与按 12 位地理码定位。"""

from __future__ import annotations

import functools
import sqlite3
from typing import Any

# Explicit GB/T 2260 province scopes. No county inferred from relative place names.
PROVINCES = {"510000000000": "四川省", "630000000000": "青海省"}

# Township prefixes verified against the 2021 MEM intensity bulletin and region dictionary.
INTENSITY_TOWNS = {
    county + town + "000"
    for county, towns in {
        "632626": "100 101 200 201", "632621": "100 101 200 201 202 203 204 205",
        "632624": "100 201 202 203 206 207 208", "632623": "100 200 201 202 203 204",
        "632726": "203", "632723": "102 103", "632822": "201 202 203 103",
        "513332": "206 207 210 211",
    }.items()
    for town in towns.split()
}

VERIFIED_PREFECTURES = {
    "610700000000": ("陕西省", "汉中市", ()),
    "632600000000": ("青海省", "果洛藏族自治州", ("果洛州",)),
}


@functools.lru_cache(maxsize=4)
def _load_province_prefixes(regions_uri: str) -> tuple[tuple[str, str], ...]:
    """按 2 位省级编码缓存省级名称前缀，进程内仅扫描一次。"""
    db = sqlite3.connect(regions_uri, uri=True)
    try:
        rows = db.execute(
            "SELECT substr(code,1,2) pfx, province FROM regions GROUP BY pfx, province"
        ).fetchall()
        return tuple((r[1], r[0]) for r in rows)
    finally:
        db.close()


@functools.lru_cache(maxsize=256)
def lookup_regions(regions_uri: str, q: str) -> tuple[dict[str, Any], ...]:
    """根据数字前缀或中文关键词查询最多 30 条行政区划（只读缓存）。"""
    db = sqlite3.connect(regions_uri, uri=True)
    db.row_factory = sqlite3.Row
    try:
        compact = q.replace(" ", "")
        if compact in INTENSITY_TOWNS:
            label = _find_range(db, "regions", compact[:9], 4)
            if label:
                return (dict(code=compact, province=label[0], location=label[1]),)
        if compact in PROVINCES:
            return (dict(code=compact, province=PROVINCES[compact], location=PROVINCES[compact]),)
        for code, (province, prefecture, aliases) in VERIFIED_PREFECTURES.items():
            if compact in (code, code[:6], prefecture, province + prefecture, *aliases):
                label = _find_range(db, "regions", code[:4], 2)
                if label == (province, f"{province} {prefecture}"):
                    return (dict(code=code, province=province, location=label[1]),)
        if q.isascii() and q.isdigit():
            rs = db.execute(
                "SELECT * FROM regions WHERE code>=? AND code<? LIMIT 30",
                (q, q + ":"),
            )
            return tuple(dict(r) for r in rs)

        tokens = [t for t in q.split() if t]
        prefixes = _load_province_prefixes(regions_uri)
        matched_prov = next(
            ((name, code) for name, code in prefixes if compact.startswith(name)),
            None,
        )
        range_sql = "code>=? AND code<? AND " if matched_prov else ""
        range_params = [matched_prov[1], matched_prov[1] + ":"] if matched_prov else []

        if tokens:
            cond = " AND ".join("instr(location,?)>0" for _ in tokens)
            rows = db.execute(
                f"SELECT * FROM regions WHERE {range_sql}{cond} LIMIT 30",
                range_params + tokens,
            ).fetchall()
            if rows:
                return tuple(dict(r) for r in rows)

        if matched_prov:
            rest = compact[len(matched_prov[0]) :]
            if rest:
                rows = db.execute(
                    "SELECT * FROM regions WHERE code>=? AND code<? AND instr(replace(location,' ',''),?)>0 LIMIT 30",
                    (matched_prov[1], matched_prov[1] + ":", rest),
                ).fetchall()
                if rows:
                    return tuple(dict(r) for r in rows)

        rows = db.execute(
            f"SELECT * FROM regions WHERE {range_sql}instr(replace(location,' ',''),?)>0 LIMIT 30",
            range_params + [compact],
        ).fetchall()
        return tuple(dict(r) for r in rows)
    finally:
        db.close()


def find_region(db: sqlite3.Connection, code: str) -> tuple[str, str] | None:
    """先精确匹配，再解析有区划依据的市州或县级范围。"""
    row = db.execute(
        "SELECT province,location FROM geo.regions WHERE code=?", (code,)
    ).fetchone()
    if row:
        return row[0], row[1]
    if code in PROVINCES:
        name = PROVINCES[code]
        hit = db.execute(
            "SELECT 1 FROM geo.regions WHERE code>=? AND code<? AND province=? LIMIT 1",
            (code[:2], code[:2] + ":", name),
        ).fetchone()
        return (name, name) if hit else None
    if code in INTENSITY_TOWNS:
        return _find_range(db, "geo.regions", code[:9], 4)
    if len(code) != 12 or not code.isascii() or not code.isdigit() or not code.endswith("000000"):
        return None
    if code in VERIFIED_PREFECTURES:
        province, prefecture, _ = VERIFIED_PREFECTURES[code]
        label = _find_range(db, "geo.regions", code[:4], 2)
        if label == (province, f"{province} {prefecture}"):
            return label
        return None
    prefix = code[:6]
    if prefix.endswith("00"):
        return None
    return _find_range(db, "geo.regions", prefix, 3)


def _find_range(db: sqlite3.Connection, table: str, prefix: str, levels: int) -> tuple[str, str] | None:
    labels = set()
    for province, location in db.execute(
        f"SELECT province,location FROM {table} WHERE code>=? AND code<?",
        (prefix, prefix + ":"),
    ):
        parts = location.split()
        if len(parts) < levels or parts[0] != province:
            return None
        labels.add((province, " ".join(parts[:levels])))
        if len(labels) > 1:
            return None
    return next(iter(labels), None)
