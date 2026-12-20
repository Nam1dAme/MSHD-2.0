"""Validate the local real-data slice and a separate SQLite restore."""

import csv
from datetime import datetime, timedelta
import hashlib
import io
import json
from pathlib import Path
import secrets
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mshd import create_app
from scripts.backup import snapshot


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(root):
    directories = root / "tmp"
    package = directories / "m1-real-text"
    with (package / "manifest.json").open(encoding="utf-8") as stream:
        records = json.load(stream)
    files = sorted({row["source_file"] for row in records})
    seen_catalog_ids = set()
    catalog = {}
    for filename in files:
        with (root / filename).open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        for row in rows:
            assert row["id"] and row["id"] not in seen_catalog_ids, row
            assert datetime.fromisoformat(row["time"]).utcoffset() == timedelta(0), row
            assert -90 <= float(row["latitude"]) <= 90, row
            assert -180 <= float(row["longitude"]) <= 180, row
            seen_catalog_ids.add(row["id"])
        catalog[filename] = len(rows)
    assert len(records) == len({row["id"] for row in records}) == 6
    for row in records:
        assert sha256(root / row["source_file"]) == row["source_sha256"], row
        assert row["is_test_fixture"] is False, row

    with TemporaryDirectory(prefix="m3-data-", dir=directories) as folder:
        paths = Path(folder)
        key = secrets.token_urlsafe(32)
        auth = {"Authorization": f"Bearer {key}"}
        original = paths / "original.db"
        backup = paths / "backup.db"
        restored = paths / "restored.db"
        client = create_app(original, key=key).test_client()
        assert client.get("/api/reports").status_code == 401
        payload = (package / "m1-mainshocks.xlsx").read_bytes()

        def upload():
            return client.post("/api/import", headers=auth, data={
                "mode": "sheet", "file": (io.BytesIO(payload), "m1-mainshocks.xlsx"),
            })

        accepted = upload()
        assert accepted.status_code == 201 and accepted.json["inserted"] == 6
        rejected = upload()
        assert rejected.status_code == 409
        before = {
            row["id"]: client.get(f"/api/reports/{row['id']}", headers=auth).json
            for row in records
        }
        snapshot(original, backup)
        snapshot(backup, restored)
        try:
            snapshot(backup, restored)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Restore overwrote an existing database")
        recovered = create_app(restored, key=key).test_client()
        for row in records:
            reply = recovered.get(f"/api/reports/{row['id']}", headers=auth)
            assert reply.status_code == 200 and reply.json == before[row["id"]]
            for field in ("source_url", "source_sha256", "original_value"):
                assert row[field] in reply.json["desc"], row
        totals = {}
        for label in ("汶川2008", "玛多2021"):
            reply = recovered.get("/api/reports", query_string={"q": label}, headers=auth)
            assert reply.status_code == 200 and len(reply.json["items"]) == 3
            totals[label] = len(reply.json["items"])
        batch = recovered.get(f"/api/import/batches/{accepted.json['batch_id']}", headers=auth)
        assert batch.status_code == 200

    return {
        "catalog_rows": catalog,
        "unique_catalog_ids": len(seen_catalog_ids),
        "business_records": len(records),
        "event_queries_after_restore": totals,
        "http_import": accepted.status_code,
        "http_duplicate": rejected.status_code,
        "unauthenticated_query": 401,
        "exact_details_after_restore": len(before),
        "batch_query_after_restore": batch.status_code,
        "restore_overwrite_rejected": True,
    }


if __name__ == "__main__":
    result = json.dumps(run(ROOT), ensure_ascii=False, indent=2)
    (ROOT / "tmp" / "m3-data-smoke.json").write_text(result + "\n", encoding="utf-8")
    print(result)
