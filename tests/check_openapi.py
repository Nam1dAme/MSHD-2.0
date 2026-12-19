"""核对 #3 候选 OpenAPI 与实际响应。传入待验证的 YAML 路径，使用临时库。"""

import argparse
import sys
import tempfile
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mshd import app  # noqa: E402
from mshd.seed import SAMPLE  # noqa: E402


def check(spec, client):
    paths = spec["paths"]
    validate = paths["/api/codec/validate"]["post"]
    request = validate["requestBody"]["content"]["application/json"]["schema"]
    response = validate["responses"]["200"]["content"]["application/json"]["schema"]
    detail = paths["/api/reports/{code}"]["get"]["responses"]["200"]["content"]["application/json"][
        "schema"
    ]
    failures = []
    checks = 0

    def verify(label, schema, value, expected=True):
        nonlocal checks
        checks += 1
        validator = Draft202012Validator({"components": spec["components"], **schema})
        error = next(validator.iter_errors(value), None)
        if (error is None) != expected:
            failures.append(f"{label} → {error.message if error else '错误接受'}")

    parts = dict(
        region=SAMPLE[:12],
        time=SAMPLE[12:26],
        source=SAMPLE[26:29],
        carrier=SAMPLE[29],
        category=SAMPLE[30],
        subtype=SAMPLE[31:33],
        metric=SAMPLE[33:],
    )
    for name, body, status in [
        ("单条", {"id": SAMPLE}, 200),
        ("诊断", {"id": "bad"}, 200),
        ("分段", parts, 200),
        ("批量", {"ids": [SAMPLE, "bad"]}, 200),
        ("空对象", {}, 400),
        ("缺段", {"region": SAMPLE[:12]}, 400),
        ("错误数组类型", {"ids": "bad"}, 400),
    ]:
        result = client.post("/api/codec/validate", json=body)
        if result.status_code != status:
            raise RuntimeError(f"{name} HTTP {result.status_code}")
        verify(name + "请求", request, body, status == 200)
        if status == 200:
            verify(name + "响应", response, result.json)

    verify("空响应", response, {}, False)
    verify("超限", request, {"ids": [SAMPLE] * 5001}, False)
    geo = {"lon": 0, "lat": 0}
    verify("写入模拟标志", spec["components"]["schemas"]["Geo"], {**geo, "simulated": False}, False)
    verify("未知坐标字段", spec["components"]["schemas"]["GeoView"], {**geo, "extra": 0}, False)
    for name, method, url, body, status in [
        ("无坐标", client.post, "/api/reports", {"id": SAMPLE, "desc": "TEST_ONLY"}, 201),
        ("有坐标", client.patch, "/api/reports/" + SAMPLE, {"geo": geo}, 200),
    ]:
        if method(url, json=body).status_code != status:
            raise RuntimeError(name + "夹具写入失败")
        result = client.get("/api/reports/" + SAMPLE)
        if result.status_code != 200 or (result.json["geo"] is None) != (name == "无坐标"):
            raise RuntimeError(name + "夹具读取失败")
        verify(name + "详情", detail, result.json)
    for failure in failures:
        print(failure[:180])
    print(f"{checks - len(failures)}/{checks} 项符合预期")
    return bool(failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        client = app.create_app(Path(tmp) / "review.db").test_client()
        sys.exit(check(yaml.safe_load(args.spec.read_text(encoding="utf-8")), client))
