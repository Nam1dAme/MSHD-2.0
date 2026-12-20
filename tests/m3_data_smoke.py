"""Validate the local real-data slice and a separate SQLite restore."""

import csv
from contextlib import closing
from datetime import datetime, timedelta
import hashlib
import io
import json
from pathlib import Path
import secrets
import sqlite3
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mshd import create_app
from openpyxl import load_workbook
from scripts.backup import snapshot
from scripts.prepare_disaster_observations import prepare as prepare_observations
from scripts.prepare_m1_catalog import prepare as prepare_catalog


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def verify_catalog(root, records):
    files = sorted({row["source_file"] for row in records})
    seen_catalog_ids = set()
    catalog = {}
    for filename in files:
        rows = read_csv(root / filename)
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
    return catalog, len(seen_catalog_ids)


def verify_archive_restore(root, paths):
    """Use an independent fixture DB for writes that change record contents or status."""
    database = paths / "fixture.db"
    backup = paths / "fixture-backup.db"
    restored = paths / "fixture-restored.db"
    image = root / "samples" / "632626200206202105220204001011302001.png"
    original_bytes = image.read_bytes()
    report_url = f"/api/reports/{image.stem}"
    history_url = report_url + "/history"
    file_url = f"/api/files/{image.stem}"
    client = create_app(database).test_client()
    imported = client.post("/api/import", data={
        "mode": "media", "file": (io.BytesIO(original_bytes), image.name),
    })
    assert imported.status_code == 201 and imported.json["inserted"] == 1
    assert client.patch(report_url, json={"desc": "TEST_ONLY: backup and restore"}).status_code == 200
    assert client.delete(report_url).status_code == 200
    before = client.get(history_url).json
    assert before["current"]["status"] == "archived"
    assert [revision["reason"] for revision in before["history"]] == ["patch", "archive"]
    audit = client.get("/api/audit").json
    snapshot(database, backup)
    snapshot(backup, restored)
    recovered = create_app(restored).test_client()
    assert recovered.get(history_url).json == before
    assert recovered.get("/api/audit").json == audit
    assert recovered.get(file_url).status_code == 404
    with recovered.get(file_url, query_string={"status": "archived"}) as response:
        assert response.status_code == 200 and response.data == original_bytes
    return dict(
        record=image.stem,
        version=before["version"],
        archive_history_roundtrip=True,
        audit_roundtrip=True,
        attachment_sha256=hashlib.sha256(original_bytes).hexdigest(),
    )


def run(root):
    directories = root / "tmp"
    directories.mkdir(exist_ok=True)

    with TemporaryDirectory(prefix="m3-data-", dir=directories) as folder:
        paths = Path(folder)
        package = paths / "input"
        prepare_catalog(root, package)
        records = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
        catalog, catalog_id_count = verify_catalog(root, records)
        observations = prepare_observations(root, package, records)
        official = root / "data" / "imports" / "jinchuan-2008.csv"
        prefecture = root / "data" / "imports" / "prefecture-loss-verified.csv"
        unmapped = read_csv(package / "unmapped-observations.csv")
        assert len(observations) == 7
        assert len(unmapped) == 24 and all(not row["business_code"] for row in unmapped)
        assert unmapped == read_csv(root / "docs/baseline/B-unmapped-disaster-observations.csv")
        bundled = read_csv(official) + read_csv(prefecture)
        generated = read_csv(package / "disaster-observations.csv")
        assert sorted(bundled, key=lambda row: row["id"]) == sorted(generated, key=lambda row: row["id"])

        key = secrets.token_urlsafe(32)
        auth = {"Authorization": f"Bearer {key}"}
        reader = secrets.token_urlsafe(32)
        view_auth = {"Authorization": f"Bearer {reader}"}
        original = paths / "original.db"
        backup = paths / "backup.db"
        restored = paths / "restored.db"
        client = create_app(original, key=key, viewer_key=reader).test_client()
        assert client.get("/api/reports").status_code == 401

        def upload(path, headers):
            return client.post("/api/import", headers=headers, data={
                "mode": "sheet", "file": (io.BytesIO(path.read_bytes()), path.name),
            })

        accepted = upload(package / "m1-mainshocks.xlsx", auth)
        assert accepted.status_code == 201 and accepted.json["inserted"] == 6
        assert upload(official, view_auth).status_code == 403
        accepted_loss = upload(official, auth)
        assert accepted_loss.status_code == 201 and accepted_loss.json["inserted"] == 3
        accepted_prefecture = upload(prefecture, auth)
        assert accepted_prefecture.status_code == 201 and accepted_prefecture.json["inserted"] == 4
        rejected = upload(prefecture, auth)
        assert rejected.status_code == 409
        before = {}
        for row in records + observations:
            response = client.get(f"/api/reports/{row['id']}", headers=view_auth)
            assert response.status_code == 200
            before[row["id"]] = response.json
        snapshot(original, backup)
        snapshot(backup, restored)
        try:
            snapshot(backup, restored)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Restore overwrote an existing database")
        recovered = create_app(restored, key=key, viewer_key=reader).test_client()
        for row in records + observations:
            reply = recovered.get(f"/api/reports/{row['id']}", headers=view_auth)
            assert reply.status_code == 200 and reply.json == before[row["id"]]
            for field in ("source_url", "source_sha256"):
                assert row[field] in reply.json["desc"], row
            if "description" in row:
                assert row["description"] == reply.json["desc"], row
            else:
                assert row["original_value"] in reply.json["desc"], row
        totals = {}
        for label, size in (("汶川2008", 9), ("玛多2021", 4)):
            reply = recovered.get("/api/reports", query_string={"q": label}, headers=view_auth)
            assert reply.status_code == 200 and len(reply.json["items"]) == size
            totals[label] = len(reply.json["items"])
        for accepted_batch in (accepted, accepted_loss, accepted_prefecture):
            batch = recovered.get(f"/api/import/batches/{accepted_batch.json['batch_id']}", headers=auth)
            assert batch.status_code == 200 and batch.json["succeeded"] == accepted_batch.json["inserted"]
        export = recovered.get(
            "/api/export", query_string={"format": "xlsx", "q": "灾损观察"}, headers=view_auth
        )
        assert export.status_code == 200
        workbook = load_workbook(io.BytesIO(export.data), read_only=True)
        try:
            cells = [row[0] for row in workbook.active.iter_rows(min_row=2)]
            assert {cell.value for cell in cells} == {row["id"] for row in observations}
            assert len(cells) == len(observations) and all(cell.data_type == "s" for cell in cells)
        finally:
            workbook.close()
        fixture_result = verify_archive_restore(root, paths)
        with closing(sqlite3.connect(restored.resolve().as_uri() + "?mode=ro", uri=True)) as database:
            assert database.execute("PRAGMA foreign_key_check").fetchall() == []

    return {
        "catalog_rows": catalog,
        "unique_catalog_ids": catalog_id_count,
        "business_records": len(before),
        "verified_loss_observations": len(observations),
        "unmapped_observations": len(unmapped),
        "event_queries_after_restore": totals,
        "http_import": accepted.status_code,
        "http_duplicate": rejected.status_code,
        "unauthenticated_query": 401,
        "viewer_import_rejected": 403,
        "exact_details_after_restore": len(before),
        "batch_query_after_restore": 3,
        "xlsx_ids_verified_after_restore": len(cells),
        "restore_overwrite_rejected": True,
        "separate_archive_fixture": fixture_result,
    }


if __name__ == "__main__":
    result = json.dumps(run(ROOT), ensure_ascii=False, indent=2)
    (ROOT / "tmp" / "m3-data-smoke.json").write_text(result + "\n", encoding="utf-8")
    print(result)
