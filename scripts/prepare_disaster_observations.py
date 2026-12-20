"""Build the reviewed business rows and a separate list of unmappable observations."""

import csv
from datetime import datetime
import json
from pathlib import Path

from openpyxl import Workbook

from scripts.stage_disaster_sources import observations

COUNT_UNITS = {"201001": "人", "202001": "人", "203001": "人", "406001": "座"}


def write_csv(path, rows):
    if rows:
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def prepare(root: Path, output: Path, catalog: list[dict]) -> list[dict]:
    baseline = root / "docs" / "baseline"
    rules = json.loads((baseline / "B-M0-observation-sources.json").read_text(encoding="utf-8"))
    review = json.loads((baseline / "B-disaster-observation-mapping.json").read_text(encoding="utf-8"))
    sources = list(observations(root / "tmp" / "m0-source-review", rules))
    mapped = review["mapped"]
    excluded = review["excluded"]
    ids = {row["observation_id"] for row in sources}
    if len(ids) != len(sources) or mapped.keys() & excluded.keys() or ids != mapped.keys() | excluded.keys():
        raise ValueError("Each staged observation must have exactly one review decision")
    fingerprints = {(row["source_url"], row["source_sha256"]) for row in sources}
    if fingerprints != set(review["source_sha256"].items()):
        raise ValueError("A reviewed HTML source has changed. Recheck it before loading observations.")

    origin = {row["event"]: row for row in catalog if row["metric"] == "101002"}
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "灾损观察"
    sheet.append(["id", "description"])
    accepted = []
    audit = []
    for row in sources:
        key = row["observation_id"]
        context = review["source_context"].get(row["source_url"], {})
        cutoff = row["as_of_local"]
        precision = "unknown"
        if cutoff:
            precision = "hour" if cutoff.endswith("时") else "day"
        elif context.get("relative_cutoff"):
            precision = "relative"
        entry = {
            **row,
            "as_of_precision": precision,
            "publication_time_as_reported": context.get("publication_time_as_reported", ""),
            "report_date": context.get("report_date", ""),
            "relative_cutoff": context.get("relative_cutoff", ""),
            "mapping_status": "待映射",
            "reason": excluded.get(key, ""),
            "business_code": "",
        }
        audit.append(entry)
        if key in excluded:
            continue
        choice = mapped[key]
        value = row["value_as_reported"]
        if row["unit_as_reported"] != COUNT_UNITS.get(choice["metric"]) or not value.isascii() or not value.isdigit():
            raise ValueError(f"{key}: the original value or unit does not match the reviewed count")
        event = origin[row["earthquake"]]
        earthquake_time = datetime.fromisoformat(event["origin_time_beijing"])
        code = f"{choice['region']}{earthquake_time:%Y%m%d%H%M%S}3000{choice['metric']}"
        publication = entry["publication_time_as_reported"] or row["publication_date"]
        cutoff = cutoff or entry["relative_cutoff"] or "原文未标明"
        report_date = entry["report_date"] or "原文未标明"
        description = (
            f"{row['earthquake']}｜灾损观察 {key}｜{row['area_as_reported']}："
            f"{row['metric']}{row['value_as_reported']}{row['unit_as_reported']}\n"
            f"原始单位：{row['unit_as_reported']}。统计截至：{cutoff}。"
            f"作报告日期：{report_date}。网页发布时间：{publication or '原文未标明'}。\n"
            f"编码时间取关联主震的北京时间整秒（原始震发时间 UTC {event['origin_time_utc']}）。\n"
            f"来源：{row['attribution']}｜{row['source_url']}\n"
            f"原始文件 SHA-256：{row['source_sha256']}"
        )
        entry.update(mapping_status="可编码", reason="已核对行政范围、指标及原始计数单位", business_code=code)
        sheet.append([code, description])
        accepted.append({
            **entry,
            "id": code,
            "event": row["earthquake"],
            "description": description,
            "scope": choice["scope"],
            "region_evidence_url": review["region_evidence"][choice["region"]],
            "origin_time_utc": event["origin_time_utc"],
            "event_source_url": event["source_url"],
            "indicator_code": choice["metric"],
        })

    if len({row["id"] for row in accepted}) != len(accepted):
        raise ValueError("Reviewed observations have a 36-digit code collision")
    workbook.save(output / "disaster-observations.xlsx")
    write_csv(output / "disaster-observations.csv", [
        {"id": row["id"], "description": row["description"]} for row in accepted
    ])
    write_csv(output / "observation-review.csv", audit)
    write_csv(output / "unmapped-observations.csv", [row for row in audit if not row["business_code"]])
    (output / "observation-manifest.json").write_text(
        json.dumps(accepted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return accepted
