"""Isolated acceptance tests. No connection to a user's database."""

import csv
import io
import os
import sys
import tempfile
from contextlib import closing
from pathlib import Path
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from mshd import app, seed
from disaster_lifecycle_service.lifecycle_engine.retention import expire
from disaster_lifecycle_service import SCHEMA_PATH as LIFECYCLE_SCHEMA
from disaster_lifecycle_service.domain_aggregate.disaster_record import insert
from iam_audit_service import SCHEMA_PATH as AUDIT_SCHEMA
from ingestion_service import SCHEMA_PATH as INGESTION_SCHEMA
from ingestion_service import codec
from mshd.seed import SAMPLE, SAMPLES
from mshd_shared.database import connect, init
from situation_analytics_service.topic_search.query import search
from werkzeug.datastructures import MultiDict
from openpyxl import load_workbook


class System(unittest.TestCase):
    # 每条用例使用独立库，失败退出也由测试框架回收临时目录。
    def setUp(self):
        (root / "tmp").mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=root / "tmp")
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "isolated.db"
        self.app = app.create_app(self.path, 2)
        self.c = self.app.test_client()

    def add(self, code=SAMPLE, value="面积"):
        return self.c.post("/api/reports", json=dict(id=code, desc=value))

    def upload(self, *files, mode="sheet"):
        return self.c.post(
            "/api/import",
            data=MultiDict(
                [("mode", mode)]
                + [("file", (io.BytesIO(f.read_bytes()), f.name)) for f in files]
            ),
        )

    def test_reference_catalog_and_loss_sources_are_separate_from_business_records(self):
        self.assertEqual(self.add().status_code, 201)
        with self.c.get("/reference") as page:
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"/static/js/reference.js", page.data)
        catalog = self.c.get("/api/reference").json
        self.assertEqual(catalog["totals"], {"catalog": 801, "loss": 24})
        self.assertEqual((catalog["total"], len(catalog["items"])), (801, 20))
        next_page = self.c.get("/api/reference?page=2").json
        self.assertFalse({row["id"] for row in catalog["items"]} & {row["id"] for row in next_page["items"]})
        for collection, count in (("wenchuan", 740), ("maduo", 61)):
            self.assertEqual(self.c.get("/api/reference", query_string={"collection": collection}).json["total"], count)
        event, = self.c.get("/api/reference?q=usp000g650&min_mag=7.9&start=2008-05-12&end=2008-05-12").json["items"]
        self.assertEqual((event["id"], event["time"], event["mag"]), ("usp000g650", "2008-05-12T06:28:01.570Z", "7.9"))
        self.assertIn("/eventpage/usp000g650/", event["source_url"])
        self.assertEqual(len(event["source_sha256"]), 64)
        for collection, count in (("wenchuan", 13), ("maduo", 11)):
            self.assertEqual(self.c.get("/api/reference", query_string={"dataset": "loss", "collection": collection}).json["total"], count)
        loss, = self.c.get("/api/reference?dataset=loss&q=md-early-01").json["items"]
        self.assertEqual((loss["as_of_local"], loss["value_as_reported"], loss["unit_as_reported"]),
                         ("2021-05-22 10时", "8", "人"))
        self.assertTrue(loss["source_url"].startswith("https://www.xinhuanet.com/"))
        self.assertTrue(loss["reason"])
        self.assertEqual(loss["business_code"], "")
        self.assertEqual(self.c.get("/api/reports").json["summary"]["total"], 1)
        self.assertEqual(self.c.post("/api/reference").status_code, 405)

    def test_reference_filters_and_viewer_permissions(self):
        for params in (
            "dataset=missing", "collection=other", "page=-1", "min_mag=nan",
            "start=2021-02-30", "start=2021-06-01&end=2021-05-01", "dataset=loss&min_mag=4",
        ):
            self.assertEqual(self.c.get("/api/reference?" + params).status_code, 400, params)
        restricted = app.create_app(self.path, key="admin-test", viewer_key="viewer-test").test_client()
        self.assertEqual(restricted.get("/api/reference").status_code, 401)
        viewer = {"Authorization": "Bearer viewer-test"}
        self.assertEqual(restricted.get("/api/reference", headers=viewer).json["total"], 801)
        self.assertEqual(restricted.post("/api/reference", headers=viewer).status_code, 403)

    def test_county_scope_does_not_resolve_to_a_village(self):
        for prefix, expected in (
            ("513221", "四川省 阿坝藏族羌族自治州 汶川县"),
            ("632626", "青海省 果洛藏族自治州 玛多县"),
        ):
            with self.subTest(prefix=prefix):
                code = prefix + "000000" + SAMPLE[12:]
                response = self.c.post("/api/codec/validate", json={"id": code})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json["decoded"]["location"], expected)
        town = self.c.post("/api/codec/validate", json={"id": "632626200000" + SAMPLE[12:]})
        self.assertTrue(town.json["valid"])
        self.assertEqual(town.json["decoded"]["location"], "青海省 果洛藏族自治州 玛多县 黄河乡")
        for region in ("513221100000", "632500000000", "999999000000"):
            with self.subTest(region=region):
                result = self.c.post("/api/codec/validate", json={"id": region + SAMPLE[12:]})
                self.assertFalse(result.json["valid"])

    def test_prefecture_scope_uses_verified_names_without_accepting_arbitrary_prefixes(self):
        for prefix, name, location in (
            ("610700", "汉中市", "陕西省 汉中市"),
            ("632600", "果洛州", "青海省 果洛藏族自治州"),
        ):
            code = prefix + "000000"
            response = self.c.post("/api/codec/validate", json={"id": code + SAMPLE[12:]})
            self.assertTrue(response.json["valid"])
            self.assertEqual(response.json["decoded"]["location"], location)
            self.assertEqual(self.c.get("/api/regions", query_string={"q": name}).json[0]["code"], code)
        for prefix in ("610000", "610100", "632000"):
            response = self.c.post("/api/codec/validate", json={"id": prefix + "000000" + SAMPLE[12:]})
            self.assertFalse(response.json["valid"])

    def test_01_example(self):
        r = self.c.post("/api/codec", json={"id": SAMPLE}).json
        self.assertEqual(
            (
                r["location"],
                r["occurred"],
                r["origin"],
                r["form"],
                r["kind"],
                r["subtype"],
                r["metric"],
            ),
            (
                "青海省 果洛藏族自治州 玛多县 黄河乡 果洛新村",
                "2021-05-22 02:04:00",
                "后方地震应急指挥部",
                "文字",
                "房屋破坏",
                "砖木",
                "一般损坏面积",
            ),
        )

    # 遍历各大类允许的子类和指标，核对代码从 1 起算的规则。
    def test_02_combinations(self):
        db = connect(self.path)
        self.addCleanup(db.close)
        count = 0
        for cat, names in codec.TYPES.items():
            for sub, name in enumerate(names, 1):
                for n, metric in enumerate(codec.METRICS[cat], 1):
                    parts = dict(
                        region=SAMPLE[:12],
                        time="20240229000000",
                        source="101",
                        carrier="0",
                        category=cat,
                        subtype=f"{sub:02}",
                        metric=f"{n:03}",
                    )
                    decoded = codec.decode(codec.encode(parts), db)
                    self.assertEqual(
                        (decoded["subtype"], decoded["metric"]), (name, metric)
                    )
                    count += 1
        self.assertEqual(count, 68)
        for src in codec.SOURCES:
            self.assertEqual(
                codec.decode(SAMPLE[:26] + src + "0504002", db)["metric"], "灾害范围"
            )
        self.assertEqual(self.c.post("/api/codec", json=parts).status_code, 200)

    def test_03_invalid(self):
        for code in [
            SAMPLE[1:],
            int(SAMPLE),
            "0" * 12 + SAMPLE[12:],
            SAMPLE[:12] + "20210229" + SAMPLE[20:],
            SAMPLE[:26] + "999" + SAMPLE[29:],
            SAMPLE[:29] + "7" + SAMPLE[30:],
            SAMPLE[:30] + "201003",
            SAMPLE[:30] + "500001",
            SAMPLE[:-1] + "０",
            SAMPLE + "\n",
        ]:
            self.assertEqual(self.add(code).status_code, 400, code)
        self.assertEqual(self.add(value="x" * 2001).status_code, 400)
        self.assertEqual(self.add(value="x" * 2000).status_code, 201)

    def test_04_regions(self):
        for q in ["632626200206", "果洛新村"]:
            self.assertIn(
                SAMPLE[:12],
                [r["code"] for r in self.c.get("/api/regions", query_string={"q": q}).json],
            )
        self.assertEqual(self.c.get("/api/regions?q=1").status_code, 400)

    def test_05_crud(self):
        self.assertEqual(self.add().status_code, 201)
        self.assertEqual(self.add().status_code, 409)
        url = "/api/reports/" + SAMPLE
        self.assertEqual(self.c.patch(url, json={"desc": "修订"}).status_code, 200)
        self.assertEqual(self.c.get(url).json["desc"], "修订")
        self.assertEqual(self.c.delete(url).status_code, 200)
        self.assertEqual(self.c.get(url).status_code, 404)
        revisions = self.c.get(url + "/history").json
        self.assertEqual(revisions["version"], 3)
        self.assertEqual(revisions["current"]["status"], "archived")
        self.assertEqual(
            [(item["reason"], item["record"]["desc"]) for item in revisions["history"]],
            [("patch", "面积"), ("archive", "修订")],
        )
        self.assertEqual(self.c.get(url + "?status=archived").json["desc"], "修订")
        self.assertEqual(self.c.get("/api/reports").json["summary"]["total"], 0)
        self.assertEqual(self.c.get("/api/reports?status=archived").json["summary"]["total"], 1)
        self.assertEqual(self.c.delete(url).json, {"deleted": 1})
        self.assertEqual(
            [r["action"] for r in self.c.get("/api/audit").json],
            ["archive", "patch", "insert"],
        )

    def test_06_sheets(self):
        self.assertEqual(self.upload(SAMPLES / "import.xlsx").json["inserted"], 3)
        self.assertEqual(self.upload(SAMPLES / "qinghai.csv").json["inserted"], 1)
        self.assertEqual(self.c.get("/api/reports").json["summary"]["events"], 2)

    def test_legacy_database_keeps_records_and_gains_history(self):
        path = self.path.with_name("legacy.db")
        init(path, (INGESTION_SCHEMA, LIFECYCLE_SCHEMA, AUDIT_SCHEMA))
        with closing(connect(path)) as db:
            insert(db, [{"id": SAMPLE, "desc": "旧数据库原值"}])
        client = app.create_app(path).test_client()
        url = "/api/reports/" + SAMPLE
        self.assertEqual(client.get(url + "/history").json["version"], 1)
        self.assertEqual(client.patch(url, json={"desc": "旧数据库原值"}).status_code, 200)
        self.assertEqual(client.patch(url, json={"desc": "回滚", "geo": {}}).status_code, 400)
        self.assertEqual(client.get(url + "/history").json["version"], 1)
        self.assertEqual(client.patch(url, json={"desc": "新版本"}).status_code, 200)
        source_variant = SAMPLE[:26] + "100" + SAMPLE[29:]
        self.assertEqual(client.post("/api/reports", json={"id": source_variant, "desc": "另一来源夹具"}).status_code, 201)
        restarted = app.create_app(path).test_client()
        history = restarted.get(url + "/history").json
        self.assertEqual(history["current"]["desc"], "新版本")
        self.assertEqual(history["history"][0]["record"]["desc"], "旧数据库原值")
        self.assertEqual(restarted.get("/api/reports?source=100").json["items"][0]["id"], source_variant)
        self.assertEqual(restarted.get("/api/reports").json["summary"]["total"], 2)

    # 首行合法时再让第二行失败，才能验证整个事务确实回滚。
    def test_07_rollback(self):
        for row, status in [("abc", 400), (SAMPLE, 409)]:
            content = ("id,desc\n" + SAMPLE + ",ok\n" + row + ",err").encode()
            res = self.c.post("/api/import", data={"file": (io.BytesIO(content), "a.csv")})
            self.assertEqual(res.status_code, status)
            self.assertEqual(self.c.get("/api/reports").json["summary"]["total"], 0)
        for name in ("bad.xls", "bad.xlsx", "bad.csv"):
            self.assertEqual(
                self.c.post(
                    "/api/import", data={"file": (io.BytesIO(b"bad"), name)}
                ).status_code,
                400,
            )

    def test_08_media(self):
        files = list(SAMPLES.glob("632*"))
        self.assertEqual(self.upload(*files, mode="media").json["inserted"], 3)
        for f in files:
            res = self.c.get("/api/files/" + f.stem)
            self.assertEqual(res.data, f.read_bytes())
            self.c.delete("/api/reports/" + f.stem)
            self.assertEqual(self.c.get("/api/files/" + f.stem).status_code, 404)
            with self.c.get("/api/files/" + f.stem + "?status=archived") as archived:
                self.assertEqual(archived.data, f.read_bytes())

    def test_09_format(self):
        for ext, data in [("png", b"bad"), ("mp3", b"ID3"), ("exe", b"bad")]:
            r = self.c.post(
                "/api/import",
                data={
                    "mode": "media",
                    "file": (io.BytesIO(data), SAMPLE[:29] + "1302001." + ext),
                },
            )
            self.assertEqual(r.status_code, 400)
        self.assertEqual(self.add(SAMPLE[:29] + "2302001").status_code, 400)
        r = self.c.post(
            "/api/import",
            data={
                "mode": "media",
                "file": (io.BytesIO(b"data"), SAMPLE[:29] + "4302001.bin"),
            },
        )
        self.assertEqual(r.status_code, 201)

    def test_10_query(self):
        seed.load(self.path)
        r = self.c.get("/api/reports?size=3&page=2").json
        self.assertEqual(
            (r["summary"]["total"], r["summary"]["events"], len(r["items"])), (97, 36, 3)
        )
        self.assertEqual(sum(a["n"] for a in r["kinds"]), 97)
        self.assertEqual(sum(a["n"] for a in r["days"]), 97)
        query = dict(
            start="2021-05-22",
            end="2021-05-22",
            category="3",
            carrier="0",
            source="101",
            province="青海省",
            q="果洛新村",
        )
        self.assertEqual(
            self.c.get("/api/reports", query_string=query).json["items"][0]["id"], SAMPLE
        )
        for q in [
            "page=0",
            "size=101",
            "start=2024-02-30",
            "start=2024-01-02&end=2024-01-01",
            "carrier=5",
        ]:
            self.assertEqual(self.c.get("/api/reports?" + q).status_code, 400)

    def test_11_export(self):
        self.add(value="=1+1")
        self.upload(SAMPLES / "import.xlsx")
        data = self.c.get("/api/export?province=青海省").data.decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(data)))
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["id"], rows[0]["desc"]), (SAMPLE, "'=1+1"))
        with self.c.get("/api/export?format=xlsx&province=青海省&size=1") as response:
            self.assertEqual(response.mimetype, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            book = load_workbook(io.BytesIO(response.data))
        rows = list(book.active.rows)
        self.assertEqual(len(rows), 2)
        self.assertEqual([(cell.value, cell.data_type) for cell in rows[1][:2]],
                         [(SAMPLE, "s"), ("=1+1", "s")])
        self.assertEqual(self.c.get("/api/export?format=pdf").status_code, 400)

    # 固定时钟分别检查到期前一秒和恰好到期时的结果。
    def test_12_retention(self):
        with patch("mshd_shared.clock.time.time", return_value=1000000):
            self.upload(*list(SAMPLES.glob("632*")), mode="media")
        with patch("mshd_shared.clock.time.time", return_value=1000000 + 172799):
            self.add()
            self.assertEqual(
                self.c.post("/api/expire", json={"confirm": True}).json["expired"], 0
            )
        with patch("mshd_shared.clock.time.time", return_value=1000000 + 172800):
            self.assertEqual(self.c.post("/api/expire", json={}).status_code, 400)
            self.assertEqual(
                self.c.post("/api/expire", json={"confirm": True}).json["expired"], 3
            )
            self.assertEqual(self.c.get("/api/reports/" + SAMPLE).status_code, 200)
            self.assertEqual(self.c.post("/api/expire", json={"confirm": True}).json["expired"], 0)
            expired = self.c.get("/api/reports?status=expired").json["items"]
            self.assertEqual(len(expired), 3)
            url = "/api/reports/" + expired[0]["id"]
            self.assertEqual(self.c.patch(url, json={"desc": "失效后修改"}).status_code, 404)
            self.assertEqual(self.c.delete(url).status_code, 200)
            reopened = app.create_app(self.path, 2).test_client().get(url + "/history").json
            self.assertEqual(reopened["current"]["status"], "archived")
            self.assertEqual([v["reason"] for v in reopened["history"]], ["expire", "archive"])
            self.assertEqual(self.c.get("/api/reports?status=typo").status_code, 400)

    def test_viewer_can_query_and_export_but_cannot_manage(self):
        client = app.create_app(self.path, key="admin-test", viewer_key="viewer-test").test_client()
        viewer = {"Authorization": "Bearer viewer-test"}
        admin = {"Authorization": "Bearer admin-test"}
        self.assertEqual(client.get("/api/reports").status_code, 401)
        self.assertEqual(client.get("/api/config", headers=viewer).json["role"], "viewer")
        self.assertEqual(client.get("/api/reports", headers=viewer).status_code, 200)
        self.assertEqual(client.get("/api/export?format=xlsx", headers=viewer).status_code, 200)
        self.assertEqual(client.post("/api/codec", json={"id": SAMPLE}, headers=viewer).status_code, 200)
        for method, path in (
            ("POST", "/api/reports"), ("PATCH", "/api/reports/" + SAMPLE),
            ("DELETE", "/api/reports/" + SAMPLE), ("POST", "/api/import"),
            ("POST", "/api/expire"), ("GET", "/api/audit"),
            ("GET", "/api/import/batches"),
        ):
            self.assertEqual(client.open(path, method=method, headers=viewer).status_code, 403)
        self.assertEqual(client.post("/api/reports", headers=admin, json={"id": SAMPLE, "desc": "夹具"}).status_code, 201)
        self.assertEqual(client.get("/api/audit", headers=admin).json[0]["action"], "insert")

    def test_13_auth(self):
        c = app.create_app(self.path, key="test-key").test_client()
        self.assertEqual(c.get("/api/reports").status_code, 401)
        self.assertEqual(
            c.get("/api/reports", headers={"Authorization": "Bearer test-key"}).status_code,
            200,
        )
        self.assertEqual(
            self.c.post(
                "/api/reports", headers={"Origin": "https://example.org"}
            ).status_code,
            403,
        )
        self.assertEqual(self.c.get("/api/health").json["status"], "ok")

    # 并发请求共用数据库但各用一个客户端，预期只有一次写入成功。
    def test_14_race(self):
        def post(i):
            return (
                self.app.test_client().post("/api/reports", json={"id": SAMPLE}).status_code
            )

        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sorted(pool.map(post, range(4))), [201, 409, 409, 409])

    def test_15_restart(self):
        self.add()
        self.assertEqual(
            app.create_app(self.path)
            .test_client()
            .get("/api/reports/" + SAMPLE)
            .json["id"],
            SAMPLE,
        )

    # 使用独立内存模型核对同一批文字和图片的解码与分类。
    def test_16_reference(self):
        try:
            import reference
        except ModuleNotFoundError:
            from tests import reference

        media = next(SAMPLES.glob("632*.png"))
        items = reference.ingest(
            [(SAMPLE, "500 平方米")], [(media.name, media.read_bytes())]
        )
        records = reference.change({}, items, 10)
        self.upload(SAMPLES / "qinghai.csv")
        self.upload(media, mode="media")
        response = self.c.get("/api/reports?category=3").json
        decoded = reference.query(records, "3")
        self.assertEqual(
            {x["label"]: x["n"] for x in response["kinds"]}, reference.chart(decoded)
        )
        for row in response["items"]:
            self.assertEqual(
                decoded[row["id"]],
                tuple(
                    row[k]
                    for k in (
                        "region",
                        "occurred",
                        "origin",
                        "form",
                        "kind",
                        "subtype",
                        "metric",
                    )
                ),
            )
        self.assertEqual(reference.purge(records, 10), {})
        self.assertRaises(ValueError, reference.change, records, items, 20)


    def test_17_geography(self):
        url = "/api/reports/" + SAMPLE
        geo = dict(lon=98.21, lat=34.91, radii=[10, 25, 50])
        post = lambda g: self.c.post("/api/reports", json=dict(id=SAMPLE, desc="测试", geo=g))
        self.assertEqual(post(dict(geo, lat=91)).status_code, 400)
        self.assertEqual(post(geo).status_code, 201)
        self.assertEqual(self.c.get(url).json["geo"], dict(geo, simulated=False))
        self.assertEqual(self.c.patch(url, json=dict(desc="保留")).status_code, 200)
        for invalid in [dict(geo, lon=181), dict(geo, lat=True), {}, dict(geo, simulated=True),
                        *[dict(geo,radii=x) for x in [[0], [-1], [20, 1], [1, 1], ["1"],
                                                      [1001], [1, 2, 3, 4], None]]]:
            self.assertEqual(self.c.patch(url, json=dict(desc="回滚",geo=invalid)).status_code, 400)
            self.assertEqual(self.c.get(url).json["desc"], "保留")
        self.assertEqual(self.c.get(url).json["geo"]["radii"], geo["radii"])
        self.c.patch(url, json=dict(geo=None))
        self.assertIsNone(self.c.get(url).json["geo"])
        self.c.patch(url, json=dict(geo=geo))
        self.c.delete(url)
        db = connect(self.path)
        self.addCleanup(db.close)
        self.assertEqual(db.execute("SELECT count(*) FROM report_geo").fetchone()[0], 1)
        self.assertEqual(self.c.get(url + "?status=archived").json["geo"]["lon"], geo["lon"])

    def test_18_map_groups(self):
        seed.load(self.path)
        for query in ["", "&category=3", "&start=2021-05-19&source=101", "&q=无此地点"]:
            pages = [self.c.get(f"/api/reports?map=1&size=2&page={page}"+query).json
                     for page in (1,2)]
            self.assertEqual(pages[0]["points"], pages[1]["points"])
            self.assertEqual(sum(x["n"] for x in pages[0]["points"]), pages[0]["summary"]["total"])
            for point in pages[0]["points"]:
                self.assertTrue(point["simulated"])
                self.assertEqual(len(point["radii"]), 3)
                self.assertEqual(self.c.get("/api/reports/"+point["id"]).json["region"],point["region"])
        db = connect(self.path)
        self.addCleanup(db.close)
        with patch("mshd_shared.clock.time.time", return_value=4_000_000_000):
            self.assertEqual(expire(db, 2), 97)
        self.assertEqual(db.execute("SELECT count(*) FROM report_geo").fetchone()[0], 97)
        self.assertEqual(self.c.get("/api/reports").json["summary"]["total"], 0)

    def test_19_regressions(self):
        # 1. 兼容需求文档示例表头 id,description 以及 GB18030 编码与尾随空行。
        csv_gbk = ("id,description\n" + SAMPLE + ",500平方米\n" + "\n" * 1050).encode("gb18030")
        res = self.c.post("/api/import", data={"file": (io.BytesIO(csv_gbk), "req.csv")})
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json["inserted"], 1)

        # 2. DELETE 返回 deleted=1；415 与错误参数返回中文 JSON；负数值导出不被误转义。
        self.assertEqual(self.c.delete("/api/reports/" + SAMPLE).json, {"deleted": 1})
        self.assertEqual(self.add(value="-5 °C").status_code, 409)
        self.assertEqual(self.add(code=SAMPLE[:26] + "100" + SAMPLE[29:], value="-5 °C").status_code, 201)
        csv_out = self.c.get("/api/export").data.decode("utf-8-sig")
        self.assertIn("-5 °C", csv_out)
        self.assertNotIn("'-5 °C", csv_out)
        r415 = self.c.post("/api/reports", data="raw", content_type="text/plain")
        self.assertEqual(r415.status_code, 415)
        self.assertIn("application/json", r415.json["error"])
        self.assertEqual(self.c.get("/api/reports?page=abc").json["error"], "分页参数应为整数")
        self.assertEqual(
            self.c.get("/api/reports?start=bad-date").json["error"],
            "日期格式应为 YYYY-MM-DD",
        )

        # 3. encode() 拒绝非数字字段；search() 返回后不遗留未关闭事务；静态资源每次协商缓存。
        with self.assertRaises(ValueError):
            codec.encode(
                dict(
                    region="ABCDEFGHIJKL",
                    time="20210522020400",
                    source="101",
                    carrier="0",
                    category="3",
                    subtype="02",
                    metric="001",
                )
            )
        db = connect(self.path)
        self.addCleanup(db.close)
        search(db, {})
        self.assertFalse(db.in_transaction)
        with self.c.get("/static/mark.svg") as static_res:
            self.assertEqual(static_res.headers.get("Cache-Control"), "no-cache")
            etag = static_res.headers.get("ETag")
            self.assertTrue(etag)
        revalidated = self.c.get("/static/mark.svg", headers={"If-None-Match": etag})
        self.assertEqual(revalidated.status_code, 304)
        api_res = self.c.get("/api/health")
        self.assertEqual(api_res.headers.get("Cache-Control"), "no-store")
        # 4. 带省级前缀的无空格中文区划检索与前端 ES Module 入口均正常返回。
        reg = self.c.get("/api/regions", query_string={"q": "青海省玛多县"}).json
        self.assertTrue(any(r["code"].startswith("632626") for r in reg))
        with self.c.get("/") as home_res:
            self.assertEqual(home_res.status_code, 200)
            self.assertIn(b"/static/js/main.js", home_res.data)
        with self.c.get("/static/js/main.js") as js_res:
            self.assertEqual(js_res.status_code, 200)

    def test_20_codec_validate(self):
        valid = self.c.post("/api/codec/validate", json={"id": SAMPLE}).json
        self.assertTrue(valid["valid"])
        self.assertEqual(valid["errors"], [])
        self.assertEqual(valid["decoded"]["location"], "青海省 果洛藏族自治州 玛多县 黄河乡 果洛新村")
        invalid = [
            SAMPLE[1:],
            SAMPLE[:12] + "20210229000000" + SAMPLE[26:],
            SAMPLE[:26] + "999" + SAMPLE[29:],
            SAMPLE[:30] + "201003",
            "0" * 12 + SAMPLE[12:],
        ]
        res = self.c.post("/api/codec/validate", json={"ids": [SAMPLE, *invalid]}).json
        self.assertEqual((res["total"], res["valid"], res["invalid"]), (6, 1, 5))
        self.assertEqual(
            [item["errors"][0]["error_code"] for item in res["results"][1:]],
            ["E101", "E102", "E103", "E104", "E105"],
        )
        for item in res["results"][1:]:
            self.assertFalse(item["valid"])
            self.assertTrue(item["errors"][0]["suggestion"])
            self.assertNotIn("decoded", item)
        # 一次校验收集全部问题（时间、来源/载体、灾情组合、区划）。
        bad = "000000000000" + "20210229000000" + "999" + "9" + "999999"
        multi = self.c.post("/api/codec/validate", json={"id": bad}).json
        self.assertEqual(
            {e["error_code"] for e in multi["errors"]},
            {"E102", "E103", "E104", "E105"},
        )
        self.assertEqual(
            self.c.post("/api/codec/validate", json={"ids": "x"}).status_code, 400
        )

    def test_21_partial_import_report(self):
        valid2 = SAMPLE[:26] + "100" + "0" + "401002"
        csv_text = (
            "id,desc\n"
            + SAMPLE
            + ",500 平方米\n"
            + SAMPLE[:30]
            + "201003,坏组合\n"
            + SAMPLE
            + ",重复\n"
            + "abc,坏编码\n"
            + valid2
            + ",道路受损\n"
        )
        res = self.c.post(
            "/api/import",
            data={
                "file": (io.BytesIO(csv_text.encode()), "batch.csv"),
                "on_error": "continue",
            },
        )
        self.assertEqual(res.status_code, 201)
        body = res.json
        self.assertEqual(
            (body["inserted"], body["failed"], body["status"], body["total"]),
            (2, 3, "partial", 5),
        )
        self.assertTrue(body["batch_id"].startswith("imp_"))
        self.assertEqual(
            body["report_url"], f"/api/import/batches/{body['batch_id']}/report"
        )
        self.assertEqual([e["line"] for e in body["errors"]], [3, 4, 5])
        self.assertEqual(
            [e["error_code"] for e in body["errors"]], ["E104", "E109", "E101"]
        )
        for error in body["errors"]:
            self.assertTrue(error["message"] and error["suggestion"] and error["field"])
        self.assertEqual(self.c.get("/api/reports").json["summary"]["total"], 2)

        batch = self.c.get(f"/api/import/batches/{body['batch_id']}").json
        self.assertEqual(
            (batch["status"], batch["strategy"], batch["total"], batch["succeeded"], batch["failed"]),
            ("partial", "continue", 5, 2, 3),
        )
        self.assertEqual(len(batch["errors"]), 3)
        listed = self.c.get("/api/import/batches?limit=5").json
        self.assertEqual(listed[0]["batch_id"], body["batch_id"])
        self.assertEqual(self.c.get("/api/import/batches?limit=0").status_code, 400)
        self.assertEqual(self.c.get("/api/import/batches/imp_missing").status_code, 404)

        csv_res = self.c.get(f"/api/import/batches/{body['batch_id']}/report")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("text/csv", csv_res.headers["Content-Type"])
        rows = list(csv.DictReader(io.StringIO(csv_res.data.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 3)
        self.assertEqual((rows[0]["line"], rows[0]["error_code"]), ("3", "E104"))
        self.assertIn("suggestion", rows[0])

        xlsx_res = self.c.get(
            f"/api/import/batches/{body['batch_id']}/report?format=xlsx"
        )
        self.assertEqual(xlsx_res.status_code, 200)
        self.assertIn("spreadsheetml", xlsx_res.headers["Content-Type"])
        import openpyxl

        book = openpyxl.load_workbook(io.BytesIO(xlsx_res.data))
        try:
            sheet = book.active
            self.assertEqual(sheet.max_row, 4)
            self.assertEqual(sheet["D1"].value, "error_code")
            self.assertEqual(sheet["D2"].value, "E104")
        finally:
            book.close()
        self.assertEqual(
            self.c.get(
                f"/api/import/batches/{body['batch_id']}/report?format=pdf"
            ).status_code,
            400,
        )

    def test_22_strict_failure_report(self):
        content = (
            "id,desc\n" + SAMPLE + ",ok\n" + SAMPLE[:30] + "201003,err"
        ).encode()
        res = self.c.post(
            "/api/import", data={"file": (io.BytesIO(content), "strict.csv")}
        )
        self.assertEqual(res.status_code, 400)
        body = res.json
        self.assertEqual(body["error_code"], "E104")
        self.assertTrue(body["batch_id"] and body["suggestion"])
        self.assertEqual(
            body["report_url"], f"/api/import/batches/{body['batch_id']}/report"
        )
        self.assertEqual(self.c.get("/api/reports").json["summary"]["total"], 0)
        batch = self.c.get(f"/api/import/batches/{body['batch_id']}").json
        self.assertEqual(
            (batch["status"], batch["strategy"], batch["total"], batch["succeeded"], batch["failed"]),
            ("failed", "abort", 2, 0, 1),
        )
        self.assertEqual(
            (batch["errors"][0]["line"], batch["errors"][0]["error_code"]), (3, "E104")
        )

        # 主键冲突严格模式返回 409，同时保留错误报告。
        self.assertEqual(self.add().status_code, 201)
        dup = ("id,desc\n" + SAMPLE + ",dup").encode()
        conflict = self.c.post(
            "/api/import", data={"file": (io.BytesIO(dup), "dup.csv")}
        )
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(conflict.json["error_code"], "E109")
        rep = self.c.get(f"/api/import/batches/{conflict.json['batch_id']}").json
        self.assertEqual((rep["errors"][0]["line"], rep["errors"][0]["error_code"]), (2, "E109"))

        # 文件级解析失败同样生成可追溯的失败批次报告。
        bad = self.c.post(
            "/api/import", data={"file": (io.BytesIO(b"bad"), "bad.csv")}
        )
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(bad.json["error_code"], "E205")
        failed = self.c.get(f"/api/import/batches/{bad.json['batch_id']}").json
        self.assertEqual((failed["status"], failed["filename"]), ("failed", "bad.csv"))

    def test_report_export_handles_rejected_text(self):
        import openpyxl

        source = b"id,desc\nbad\x01id,err\n-1+1,err\n=1+1,err\n"
        response = self.c.post(
            "/api/import",
            data={"file": (io.BytesIO(source), "invalid.csv"), "on_error": "continue"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["failed"], 3)
        self.assertEqual(response.json["errors"][0]["raw_value"], "bad\x01id")
        url = response.json["report_url"]
        report = self.c.get(url)
        self.assertEqual(report.status_code, 200)
        rows = list(csv.DictReader(io.StringIO(report.data.decode("utf-8-sig"))))
        self.assertEqual([r["target"] for r in rows], ["bad\x01id", "'-1+1", "'=1+1"])
        xlsx = self.c.get(url + "?format=xlsx")
        self.assertEqual(xlsx.status_code, 200)
        book = openpyxl.load_workbook(io.BytesIO(xlsx.data))
        self.addCleanup(book.close)
        for column in ("C", "H"):
            cells = book.active[column][1:]
            self.assertEqual([c.value for c in cells], [r"bad\x01id", "'-1+1", "'=1+1"])
            self.assertTrue(all(c.data_type == "s" for c in cells))

    def test_strict_report_tracks_original_row(self):
        # 行号含表头和空行，不能用它直接索引去空行后的记录列表。
        for lines, line in [
            (["bad,err", SAMPLE + ",ok"], 2),
            ([SAMPLE + ",ok", "", "bad,err"], 4),
        ]:
            with self.subTest(line=line):
                content = ("id,description\n" + "\n".join(lines)).encode()
                response = self.c.post(
                    "/api/import", data={"file": (io.BytesIO(content), "rows.csv")}
                )
                self.assertEqual(response.status_code, 400)
                url = response.json["report_url"]
                batch = self.c.get("/api/import/batches/" + response.json["batch_id"]).json
                (error,) = batch["errors"]
                self.assertEqual(
                    (error["line"], error["target"], error["raw_value"], error["error_code"]),
                    (line, "bad", "bad", "E101"),
                )
                report = self.c.get(url)
                self.assertEqual(report.status_code, 200)
                (row,) = csv.DictReader(io.StringIO(report.data.decode("utf-8-sig")))
                self.assertEqual(
                    (row["line"], row["target"], row["raw_value"], row["error_code"]),
                    (str(line), "bad", "bad", "E101"),
                )
                self.assertEqual(self.c.get("/api/reports").json["summary"]["total"], 0)

    def test_strict_media_failure_identifies_one_file(self):
        first, second = sorted(SAMPLES.glob("632*"))[:2]
        data = MultiDict(
            [
                ("mode", "media"),
                ("file", (io.BytesIO(first.read_bytes()), first.name)),
                ("file", (io.BytesIO(b"bad"), second.name)),
            ]
        )
        response = self.c.post("/api/import", data=data)
        self.assertEqual(response.status_code, 400)
        batch = self.c.get("/api/import/batches/" + response.json["batch_id"]).json
        (error,) = batch["errors"]
        self.assertEqual(error["line"], 2)
        self.assertEqual(
            (error["target"], error["raw_value"], error["error_code"]),
            (second.name, second.name, "E203"),
        )
        self.assertEqual(self.c.get("/api/reports").json["summary"]["total"], 0)

    def test_batch_storage_failure_rolls_back_reports(self):
        db = connect(self.path)
        self.addCleanup(db.close)
        db.execute(
            "CREATE TRIGGER reject_batch BEFORE INSERT ON import_batch "
            "BEGIN SELECT RAISE(ABORT, 'test batch write failed'); END"
        )
        for strategy in ("abort", "continue"):
            with self.subTest(strategy=strategy):
                data = io.BytesIO(f"id,description\n{SAMPLE},TEST_ONLY\n".encode())
                response = self.c.post(
                    "/api/import",
                    data={"file": (data, "fixture.csv"), "mode": "sheet", "on_error": strategy},
                )
                self.assertEqual(response.status_code, 500)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM reports").fetchone()[0], 0)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM import_batch").fetchone()[0], 0)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM audit").fetchone()[0], 0)

        db.execute("DROP TRIGGER reject_batch")
        retry = self.c.post(
            "/api/import",
            data={
                "file": (
                    io.BytesIO(f"id,description\n{SAMPLE},TEST_ONLY\n".encode()),
                    "fixture.csv",
                )
            },
        )
        self.assertEqual(retry.status_code, 201)
        self.assertEqual(retry.json["inserted"], 1)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM reports").fetchone()[0], 1)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM import_batch").fetchone()[0], 1)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM audit").fetchone()[0], 1)

    def test_partial_media_preserves_original_position_after_rejection(self):
        sample = sorted(SAMPLES.glob("632*"))[0]
        data = MultiDict(
            [
                ("mode", "media"),
                ("on_error", "continue"),
                ("file", (io.BytesIO(b"bad"), sample.name)),
                ("file", (io.BytesIO(sample.read_bytes()), sample.name)),
                ("file", (io.BytesIO(sample.read_bytes()), sample.name)),
            ]
        )
        response = self.c.post("/api/import", data=data)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["inserted"], 1)
        self.assertEqual(
            [(e["line"], e["error_code"]) for e in response.json["errors"]],
            [(1, "E203"), (3, "E109")],
        )

    def test_23_partial_media_report(self):
        valid_files = sorted(SAMPLES.glob("632*"))
        bad_magic = (io.BytesIO(b"bad"), valid_files[0].name)
        stem = valid_files[0].stem
        wrong_carrier = (
            io.BytesIO(b"ID3" + b"0" * 64),
            stem[:29] + "0" + stem[30:] + ".png",
        )
        data = MultiDict(
            [("mode", "media"), ("on_error", "continue")]
            + [("file", (io.BytesIO(f.read_bytes()), f.name)) for f in valid_files]
            + [("file", bad_magic), ("file", wrong_carrier)]
        )
        res = self.c.post("/api/import", data=data)
        self.assertEqual(res.status_code, 201)
        body = res.json
        self.assertEqual((body["inserted"], body["failed"], body["status"]), (3, 2, "partial"))
        self.assertEqual(
            [e["error_code"] for e in body["errors"]], ["E203", "E202"]
        )
        self.assertEqual(
            body["errors"][0]["target"], valid_files[0].name
        )
        self.assertEqual(self.c.get("/api/reports").json["summary"]["total"], 3)
        # 全部失败时批次状态为 failed，但错误报告仍可查询下载。
        only_bad = MultiDict([("mode", "media"), ("on_error", "continue"), ("file", (io.BytesIO(b"bad"), valid_files[0].name))])
        failed = self.c.post("/api/import", data=only_bad).json
        self.assertEqual((failed["inserted"], failed["failed"], failed["status"]), (0, 1, "failed"))
        detail = self.c.get(f"/api/import/batches/{failed['batch_id']}").json
        self.assertEqual(detail["errors"][0]["error_code"], "E203")


if __name__ == "__main__":
    unittest.main(verbosity=2)
