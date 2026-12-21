"""Read-only archive boundaries. Test bytes never enter business data."""

import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from mshd.app import create_app


class MaterialsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.app = create_app(self.root / "test.db", key="admin", viewer_key="viewer")
        self.client = self.app.test_client()
        self.headers = {"Authorization": "Bearer viewer"}
        self.overview = "/api/reference/overview"

    def test_reference_points_are_separate(self):
        self.assertEqual(self.client.get(self.overview).status_code, 401)
        response = self.client.get(self.overview, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        data = response.json
        self.assertFalse(data["stored"])
        self.assertEqual(self.client.get("/api/library", headers=self.headers).json, {"available": False})
        self.assertEqual(len({p["id"] for p in data["points"]}), 801)
        self.assertEqual(sum(p["collection"] == "maduo" for p in data["points"]), 61)
        self.assertEqual(self.client.get("/api/reports", headers=self.headers).json["items"], [])

    def test_local_file_access(self):
        data = b"test only"
        digest = hashlib.sha256(data).hexdigest()
        url = "/api/library/file/" + digest
        archive = self.root / "test.sources.db"
        with sqlite3.connect(archive) as db:
            db.execute("CREATE TABLE sources(uid,event,kind,title,url,digest,metadata,payload)")
            db.execute("CREATE TABLE links(code,event,metadata)")
            db.execute("INSERT INTO sources VALUES(?,?,?,?,?,?,?,?)",
                       (digest, "fixture", "视频", "fixture", "https://example.org", digest, "{}", data))
        db.close()
        self.assertEqual(self.client.get(url).status_code, 401)
        self.assertEqual(self.client.get(url, headers=self.headers, base_url="http://other.test").status_code, 404)
        remote = self.client.get(url, headers=self.headers, environ_overrides={"REMOTE_ADDR": "192.0.2.1"})
        self.assertEqual(remote.status_code, 404)
        result = self.client.get("/api/library?kind=视频", headers=self.headers).json
        self.assertEqual(result["total"], 1)
        self.assertNotIn("payload", result["items"][0])
        self.assertEqual(self.client.get("/api/library?observations=1", headers=self.headers).json["total"], 0)
        with self.client.get(url, headers={**self.headers, "Range": "bytes=0-3"}) as res:
            self.assertEqual(res.status_code, 206)
            self.assertEqual(res.data, b"test")
            self.assertEqual(res.headers["Cache-Control"], "no-store")
        with sqlite3.connect(archive) as db:
            db.execute("UPDATE sources SET payload=?", (b"changed",))
        db.close()
        self.assertEqual(self.client.get(url, headers=self.headers).status_code, 404)

    def test_province_and_town_region_resolution(self):
        from contextlib import closing
        from mshd_shared.database import connect
        from standard_geo_service.admin_division.region_directory import find_region

        with closing(connect(self.root / "test.db")) as db:
            self.assertEqual(find_region(db, "510000000000"), ("四川省", "四川省"))
            self.assertEqual(find_region(db, "630000000000"), ("青海省", "青海省"))
            town = find_region(db, "632626200000")
            self.assertIsNotNone(town)
            self.assertEqual(town[0], "青海省")
            self.assertIn("黄河乡", town[1])

    def test_catalog_region_and_border_exclusion(self):
        from scripts.encode_verified import catalog_measures, catalog_region

        main_wc = {
            "id": "usp000g650", "collection": "wenchuan", "type": "earthquake", "status": "reviewed",
            "place": "eastern Sichuan, China", "latitude": "31.002", "longitude": "103.322",
            "time": "2008-05-12T06:28:01.570Z", "mag": "7.9", "magType": "mwc", "depth": "19",
        }
        self.assertEqual(catalog_region(main_wc), "513221000000")
        self.assertEqual([m[1] for m in catalog_measures(main_wc)], ["101001"])

        interior_wc = {
            "id": "usp000g651", "collection": "wenchuan", "type": "earthquake", "status": "reviewed",
            "place": "25 km NNW of Tianpeng, China", "latitude": "31.2", "longitude": "103.8",
            "time": "2008-05-12T06:43:14.000Z", "mag": "6.0", "magType": "mwc", "depth": "10",
        }
        self.assertEqual(catalog_region(interior_wc), "510000000000")
        self.assertEqual([m[1] for m in catalog_measures(interior_wc)], ["101001", "101002", "101003", "101004"])

        border_wc = {
            "id": "usp000gbuv", "collection": "wenchuan", "type": "earthquake", "status": "reviewed",
            "place": "Sichuan-Gansu border region, China", "latitude": "32.189", "longitude": "104.166",
            "time": "2008-05-13T00:00:00.000Z", "mag": "5.0", "magType": "mb", "depth": "10",
        }
        self.assertIsNone(catalog_region(border_wc))

        border_md = {
            "id": "us7000eiqs", "collection": "maduo", "type": "earthquake", "status": "reviewed",
            "place": "259 km NE of Qamdo, China", "latitude": "32.9708", "longitude": "98.8816",
            "time": "2021-06-29T00:00:00.000Z", "mag": "4.5", "magType": "mb", "depth": "10",
        }
        self.assertIsNone(catalog_region(border_md))

        interior_md = {
            "id": "us6000g9ev", "collection": "maduo", "type": "earthquake", "status": "reviewed",
            "place": "297 km SSW of Xining, China", "latitude": "34.1638", "longitude": "100.4546",
            "time": "2021-12-01T00:00:00.000Z", "mag": "4.4", "magType": "mb", "depth": "10",
        }
        self.assertEqual(catalog_region(interior_md), "630000000000")
