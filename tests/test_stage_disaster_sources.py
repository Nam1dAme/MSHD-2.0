import concurrent.futures
import csv
import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from scripts.stage_disaster_sources import observations
from scripts.check_disaster_staging import create_review_db


class StagingTests(unittest.TestCase):
    """Synthetic fixtures exercise staging and local SQLite, without disaster facts."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        self.source = self.directory / "fixture.html"
        self.rules = [
            {
                "earthquake": "TEST_ONLY",
                "file": "fixture.html",
                "attribution": "TEST_ONLY",
                "url": "https://example.invalid/fixture",
                "observations": [
                    ["TEST_ONLY-1", "TEST_ONLY", "fixture metric", "unit", r"fixture: (\d+)"]
                ],
            }
        ]

    def test_stages_traceable_value_and_ignores_scripts(self):
        raw = b"<p>fixture: 5</p><script>fixture: 99</script>"
        self.source.write_bytes(raw)
        (row,) = observations(self.directory, self.rules)
        self.assertEqual(row["value_as_reported"], "5")
        self.assertEqual(row["source_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(row["mapping_status"], "awaiting_contract")
        self.assertEqual(row["as_of_local"], "")

    def test_rejects_unmatched_or_ambiguous_observation(self):
        for content in (b"<p>unknown</p>", b"<p>fixture: 5</p><p>fixture: 6</p>"):
            self.source.write_bytes(content)
            with self.assertRaisesRegex(ValueError, "expected one matching fact"):
                list(observations(self.directory, self.rules))

    def test_persist_review_rejects_tampering_and_overwrite(self):
        content = b"<p>fixture: 5</p>"
        self.source.write_bytes(content)
        (row,) = observations(self.directory, self.rules)
        csv_path = self.directory / "staging.csv"
        with csv_path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)
        database = self.directory / "review.sqlite"
        self.source.write_bytes(b"<p>fixture: 7</p>")
        with self.assertRaisesRegex(ValueError, "Source hash mismatch"):
            create_review_db(self.directory, csv_path, database)
        self.assertFalse(database.exists())
        self.source.write_bytes(content)
        result = create_review_db(self.directory, csv_path, database)
        self.assertEqual(result["by_event"], {"TEST_ONLY": 1})
        self.assertEqual(result["sample"][3], "5")
        with self.assertRaises(FileExistsError):
            create_review_db(self.directory, csv_path, database)

    def test_local_sqlite_capacity_and_concurrent_duplicate_fixture(self):
        database = self.directory / "test-only.sqlite"
        with sqlite3.connect(database) as connection:
            connection.execute("CREATE TABLE fixtures (id TEXT PRIMARY KEY)")
            connection.executemany(
                "INSERT INTO fixtures VALUES (?)", ((f"TEST_ONLY-{i}",) for i in range(10_000))
            )
        connection.close()

        def insert():
            connection = sqlite3.connect(database)
            try:
                with connection:
                    return connection.execute(
                        "INSERT OR IGNORE INTO fixtures VALUES ('TEST_ONLY-shared')"
                    ).rowcount
            finally:
                connection.close()

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(lambda _: insert(), range(16))), 1)
        connection = sqlite3.connect(database)
        try:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM fixtures").fetchone()[0], 10_001)
        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()
