"""Persist reviewed disaster observations to an isolated SQLite review file."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sqlite3


def create_review_db(source_dir, csv_path, database):
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError("No observations to review")

    source_dir = source_dir.resolve()
    digests = {}
    fields = (
        "observation_id", "earthquake", "area_as_reported", "as_of_local",
        "publication_date", "metric", "value_as_reported", "unit_as_reported",
        "attribution", "source_url", "source_file", "source_sha256", "mapping_status",
    )
    identifiers = set()
    for row in rows:
        identifier = row["observation_id"]
        if not identifier or identifier in identifiers:
            raise ValueError(f"Missing or duplicate observation ID: {identifier!r}")
        identifiers.add(identifier)
        source = (source_dir / row["source_file"]).resolve()
        if source.parent != source_dir:
            raise ValueError(f"Source is outside the review directory: {source}")
        if source not in digests:
            with source.open("rb") as stream:
                digests[source] = hashlib.file_digest(stream, "sha256").hexdigest()
        if digests[source] != row["source_sha256"]:
            raise ValueError(f"Source hash mismatch for {identifier}")
        if row["mapping_status"] != "awaiting_contract":
            raise ValueError(f"Unexpected mapping status for {identifier}")

    # Exclusive creation prevents the review from opening a business or dictionary database.
    with database.open("xb"):
        pass
    connection = sqlite3.connect(database)
    try:
        with connection:
            columns = ", ".join(f"{field} TEXT NOT NULL" for field in fields)
            connection.execute(
                f"CREATE TABLE staging ({columns}, PRIMARY KEY (observation_id))"
            )
            placeholders = ", ".join("?" for _ in fields)
            connection.executemany(
                f"INSERT INTO staging VALUES ({placeholders})",
                (tuple(row[field] for field in fields) for row in rows),
            )
    finally:
        connection.close()

    connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        by_event = dict(connection.execute(
            "SELECT earthquake, COUNT(*) FROM staging GROUP BY earthquake"
        ))
        sample = connection.execute(
            "SELECT earthquake, area_as_reported, metric, value_as_reported, "
            "unit_as_reported, source_url FROM staging ORDER BY observation_id LIMIT 1"
        ).fetchone()
        if sum(by_event.values()) != len(rows):
            raise ValueError("Persisted row count differs from the input CSV")
        return {"source_files": len(digests), "total": len(rows), "by_event": by_event, "sample": sample}
    finally:
        connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("csv", type=Path)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    print(json.dumps(create_review_db(args.source_dir, args.csv, args.database), ensure_ascii=False, indent=2))
