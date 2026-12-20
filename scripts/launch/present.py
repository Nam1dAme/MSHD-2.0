"""Prepare a fresh local presentation using the two real mainshock records."""

import argparse
import csv
import io
import json
import os
from pathlib import Path
import sys
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
try:
    from mshd.app import create_app, main as serve
    from openpyxl import load_workbook
    from scripts.prepare_disaster_observations import prepare as prepare_observations
    from scripts.prepare_m1_catalog import prepare
except ModuleNotFoundError as error:
    if __name__ != "__main__" or error.name not in {"flask", "xlrd", "openpyxl", "defusedxml", "filetype"}:
        raise
    raise SystemExit(
        f"Missing project dependency: {error.name}\n"
        "Use the project's .venv Python. See docs/baseline/B-project-presentation.md "
        "for setup and launch commands."
    ) from None


def import_workbook(client, path, expected):
    response = client.post(
        "/api/import",
        data={"mode": "sheet", "file": (io.BytesIO(path.read_bytes()), path.name)},
    )
    if response.status_code != 201 or response.json.get("inserted") != expected:
        raise RuntimeError(f"{path.name} import failed: HTTP {response.status_code} {response.get_json()}")
    return response.json["batch_id"]


def prepare_presentation():
    temporary_root = ROOT / "tmp"
    temporary_root.mkdir(exist_ok=True)
    workspace = Path(mkdtemp(prefix="mshd-presentation-", dir=temporary_root))
    assets = workspace / "input"
    mainshock_count = prepare(ROOT, assets)
    catalog = json.loads((assets / "manifest.json").read_text(encoding="utf-8"))
    observations = prepare_observations(ROOT, assets, catalog)
    database = workspace / "reports.sqlite"
    client = create_app(database).test_client()
    for row in observations:
        validation = client.post("/api/codec/validate", json={"id": row["id"]})
        if (
            validation.status_code != 200
            or not validation.json["valid"]
            or validation.json["decoded"]["location"].split()[-1] != row["area_as_reported"]
        ):
            raise RuntimeError(f"Observation {row['observation_id']} failed area/codec check")
    mainshock_batch = import_workbook(client, assets / "m1-mainshocks.xlsx", mainshock_count)
    observation_batch = (
        import_workbook(client, assets / "disaster-observations.xlsx", len(observations))
        if observations else None
    )

    client = create_app(database).test_client()
    for endpoint in ("/", "/static/js/main.js", "/api/health"):
        if client.get(endpoint).status_code != 200:
            raise RuntimeError(f"Presentation endpoint is unavailable: {endpoint}")
    lookup = {}
    for record in catalog + observations:
        lookup.setdefault(record["event"], set()).add(record["id"])
        detail = client.get(f"/api/reports/{record['id']}")
        if detail.status_code != 200 or record["source_url"] not in detail.json["desc"]:
            raise RuntimeError(f"Missing detail or source for {record['id']}")
        if "description" in record and record["description"] != detail.json["desc"]:
            raise RuntimeError(f"Observation provenance changed for {record['id']}")
    for event, expected in lookup.items():
        result = client.get("/api/reports", query_string={"q": event, "size": 100})
        if result.status_code != 200 or {row["id"] for row in result.json["items"]} != expected:
            raise RuntimeError(f"Unexpected matches for {event}")
        result = client.get("/api/export", query_string={"q": event})
        if result.status_code != 200:
            raise RuntimeError(f"Export failed for {event}")
        exported = csv.DictReader(io.StringIO(result.data.decode("utf-8-sig")))
        if {row["id"] for row in exported} != expected:
            raise RuntimeError(f"Unexpected export for {event}")
        response = client.get("/api/export", query_string={"q": event, "format": "xlsx"})
        if response.status_code != 200:
            raise RuntimeError(f"Excel export failed for {event}")
        workbook_export = load_workbook(io.BytesIO(response.data))
        ids = [row[0] for row in workbook_export.active.iter_rows(min_row=2)]
        if {cell.value for cell in ids} != expected or any(cell.data_type != "s" for cell in ids):
            raise RuntimeError(f"Unexpected Excel IDs for {event}")
    observed_ids = {row["id"] for row in observations}
    result = client.get("/api/reports", query_string={"q": "灾损观察", "size": 100})
    if result.status_code != 200 or {row["id"] for row in result.json["items"]} != observed_ids:
        raise RuntimeError("Unexpected disaster observations in the reopened database")
    counts = {event: len(ids & observed_ids) for event, ids in lookup.items()}
    verification = dict(
        mainshock_batch=mainshock_batch,
        observation_batch=observation_batch,
        mainshock_count=mainshock_count,
        disaster_observations=counts,
        all_records_by_event={event: len(ids) for event, ids in lookup.items()},
    )
    (workspace / "verification.json").write_text(
        json.dumps(verification, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Presentation verified: {mainshock_count + len(observations)} records, {len(lookup)} events", flush=True)
    print("Imported disaster observations: " + json.dumps(counts, ensure_ascii=False), flush=True)
    print(f"Isolated database: {database}", flush=True)
    return database


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate the flow without starting Waitress")
    parser.add_argument("--port", type=int, default=18066)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    database = prepare_presentation()
    if not args.check:
        os.environ.update(
            MSHD_DB=str(database),
            MSHD_HOST="127.0.0.1",
            MSHD_PORT=str(args.port),
            MSHD_TOKEN="",
            MSHD_VIEWER_TOKEN="",
        )
        serve([])
