"""Offline, idempotent import into the normal database and its private source archive."""

import csv
import hashlib
import io
import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mshd.app import create_app  # noqa: E402
from mshd_shared.config import default_db_path  # noqa: E402
from mshd_shared.database import connect  # noqa: E402
from scripts.encode_verified import expand  # noqa: E402
from openpyxl import Workbook, load_workbook  # noqa: E402
from scripts.prepare_disaster_observations import prepare as prepare_loss  # noqa: E402
from scripts.prepare_m1_catalog import prepare  # noqa: E402
from scripts.source_inventory import checked_bytes, local_index  # noqa: E402
from situation_analytics_service.topic_search.reference import snapshots  # noqa: E402


def import_reports(path, inputs):
    client = create_app(path).test_client()
    book = Workbook()
    sheet = book.active
    sheet.append(["id", "description"])
    expected = {}
    for name in ("m1-mainshocks.xlsx", "disaster-observations.xlsx"):
        original = load_workbook(inputs / name)
        for code, desc in list(original.active.values)[1:]:
            if code in expected or len(code) != 36 or not code.isascii() or not code.isdigit():
                raise ValueError(f"无效或重复编码 {code}")
            expected[code] = desc
            response = client.get("/api/reports/" + code)
            if response.status_code == 404:
                sheet.append([code, desc])
            elif response.status_code != 200 or response.json["desc"] != desc:
                raise ValueError(f"已有记录内容冲突，保留原记录 {code}")
    if sheet.max_row > 1:
        data = io.BytesIO()
        book.save(data)
        data.seek(0)
        result = client.post("/api/import", data={"mode": "sheet", "file": (data, "verified.xlsx")})
        if result.status_code != 201 or result.json["inserted"] != sheet.max_row - 1:
            raise RuntimeError(result.json)
    for code, desc in expected.items():
        if client.get("/api/reports/" + code).json["desc"] != desc:
            raise RuntimeError(code)
    print("已核对业务记录", len(expected), "新增", sheet.max_row - 1)


def stage(db, audit):
    db.execute("""CREATE TABLE IF NOT EXISTS sources(
        uid TEXT PRIMARY KEY, event TEXT NOT NULL, kind TEXT NOT NULL, title TEXT NOT NULL,
        url TEXT NOT NULL, digest TEXT NOT NULL, metadata TEXT NOT NULL, payload BLOB,
        imported TEXT DEFAULT CURRENT_TIMESTAMP)""")
    db.execute("""CREATE TABLE IF NOT EXISTS links(
        code TEXT PRIMARY KEY, uid TEXT NOT NULL, event TEXT NOT NULL, metadata TEXT NOT NULL)""")
    initial = db.total_changes

    def add(uid, event, kind, title, url, digest, meta, payload=None):
        if not url.startswith("https://") or not digest:
            raise ValueError(uid)
        old = db.execute("SELECT digest FROM sources WHERE uid=?", (uid,)).fetchone()
        if old:
            if old[0] != digest:
                raise ValueError("来源版本冲突 " + uid)
            return
        db.execute("INSERT INTO sources(uid,event,kind,title,url,digest,metadata,payload) VALUES(?,?,?,?,?,?,?,?)",
                   (uid, event, kind, title, url, digest, json.dumps(meta, ensure_ascii=False), payload))

    def link(code, uid, event, meta):
        db.execute("INSERT OR IGNORE INTO links VALUES(?,?,?,?)",
                   (code, uid, event, json.dumps(meta, ensure_ascii=False)))

    inventory, files, observations = local_index(audit)
    for row in inventory:
        digest = row["digest"]
        raw = checked_bytes(files[digest], digest)
        if not raw:
            raise ValueError(row["title"])
        add(digest, row["event"], row["kind"], row["title"], row["url"], digest, row, raw)
    catalog = snapshots()["catalog"]
    for collection in ("wenchuan", "maduo"):
        rows = [r for r in catalog if r["collection"] == collection]
        raw = checked_bytes(ROOT / rows[0]["source_file"], rows[0]["source_sha256"])
        if not raw:
            raise ValueError("原始目录校验失败 " + collection)
        original = {r["id"]: r for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))}
        if len(original) != len(rows) or any(
            row[k] != v for row in rows for k, v in original[row["id"]].items()
        ):
            raise ValueError("目录与原件不一致 " + collection)
    for r in catalog:
        event = {"wenchuan": "汶川", "maduo": "玛多"}[r["collection"]]
        title = f"M{r['mag']} {r['magType']} · {r['place']}"
        add(r["id"], event, "地震目录", title, r["source_url"], r["source_sha256"], r)
    for r in json.loads((audit.parent / "manifest.json").read_text(encoding="utf8")):
        link(r["id"], r["original_record_id"], r["event"][:2], r)
    for r in observations:
        event = r["earthquake"][:2]
        if r["business_code"]:
            link(r["business_code"], r["observation_id"], event, r)
        else:
            title = f"{r['area_as_reported']} · {r['metric']} {r['value_as_reported']} {r['unit_as_reported']}"
            add(r["observation_id"], event, "灾损观察", title, r["source_url"], r["source_sha256"], r)
    print("资料与关联新增", db.total_changes - initial)
    print(db.execute("SELECT kind,count(*) FROM sources GROUP BY kind").fetchall())
    for digest, raw in db.execute("SELECT digest,payload FROM sources WHERE payload IS NOT NULL"):
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("附件摘要不一致 " + digest)


def run(path):
    path.parent.mkdir(exist_ok=True, parents=True)
    archive = path.with_suffix(".sources.db")
    backup = ROOT / "backups" / datetime.now().strftime("sources-%Y%m%d-%H%M%S-%f")
    backup.mkdir(parents=True)
    for target in (path, archive):
        if target.exists():
            with closing(sqlite3.connect(target)) as src, closing(sqlite3.connect(backup / target.name)) as dest:
                src.backup(dest)
    print("备份目录", backup)
    with tempfile.TemporaryDirectory() as tmp:
        inputs = Path(tmp) / "inputs"
        prepare(ROOT, inputs)
        catalog = json.loads((inputs / "manifest.json").read_text(encoding="utf8"))
        prepare_loss(ROOT, inputs, catalog)
        with closing(sqlite3.connect(archive)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            stage(db, inputs / "observation-review.csv")
            import_reports(path, inputs)
            with closing(connect(path)) as reports:
                expand(reports, db)


if __name__ == "__main__":
    run(default_db_path())
