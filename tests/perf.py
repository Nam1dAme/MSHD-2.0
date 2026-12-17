"""Loopback HTTP, real Waitress instance, throwaway SQLite DB."""

import json, time, sys, tempfile, statistics, platform
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Thread
from urllib.parse import quote
from http.client import HTTPConnection

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from mshd import app, seed
from waitress import create_server


# 启动临时 HTTP 服务并准备固定样例。每组预热后才记录耗时。
def main():
    (root / "tmp").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root / "tmp") as folder:
        db = Path(folder) / "perf.db"
        application = app.create_app(db)
        seed.load(db)
        server = create_server(application, host="127.0.0.1", port=0, threads=8)
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        summary = []
        try:
            for name, endpoint in [
                ("列表与统计", "reports?map=1&size=10"),
                ("组合查询", "reports?map=1&category=3&carrier=0&q=面积"),
                ("单条详情", "reports/" + seed.SAMPLE),
            ]:
                # 计时包含网络收发、解析和断言。请求失败立即中止，避免把失败计为成功。
                def request(i):
                    client = HTTPConnection(
                        "127.0.0.1", int(server.effective_port), timeout=10
                    )
                    try:
                        start = time.perf_counter()
                        client.request(
                            "GET",
                            quote("/api/" + endpoint, safe="/?=&"),
                            headers={"Connection": "close"},
                        )
                        with client.getresponse() as response:
                            data = json.load(response)
                            assert response.status == 200
                            if endpoint.startswith("reports/"):
                                assert data["id"] == seed.SAMPLE
                            elif "category=" in endpoint:
                                assert data["items"] and all(
                                    r["category"] == "3" and r["carrier"] == "0"
                                    for r in data["items"]
                                )
                            else:
                                assert data["summary"]["total"] == 97
                        return (time.perf_counter() - start) * 1000
                    finally:
                        client.close()

                for i in range(10):
                    request(i)
                with ThreadPoolExecutor(8) as pool:
                    start = time.perf_counter()
                    times = list(pool.map(request, range(200)))
                    elapsed = time.perf_counter() - start
                # 200 次从小到大排序，第 190 个值对应下标 189。
                summary.append(
                    dict(
                        case=name,
                        url=endpoint,
                        requests=len(times),
                        workers=8,
                        errors=0,
                        avg_ms=round(statistics.mean(times), 2),
                        p95_ms=round(sorted(times)[189], 2),
                        max_ms=round(max(times), 2),
                        rps=round(200 / elapsed, 2),
                        ms=[round(t, 3) for t in times],
                    )
                )
        finally:
            server.close()
            thread.join(2)
        report = dict(
            date=time.strftime("%Y-%m-%d %H:%M:%S"),
            python=sys.version,
            system=platform.platform(),
            runs=summary,
        )
        # 默认写入 tmp/perf.json 避免污染受追踪的 evidence/；显式传入 --update-evidence 时更新证据。
        update = "--update-evidence" in sys.argv
        out_path = (root / "evidence/perf.json") if update else (root / "tmp/perf.json")
        out_path.parent.mkdir(exist_ok=True)
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
        )
        for s in summary:
            print({k: v for k, v in s.items() if k != "ms"})
        if any(s["p95_ms"] >= 500 for s in summary):
            raise SystemExit("P95 threshold exceeded")


if __name__ == "__main__":
    main()
