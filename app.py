"""MSHD HTTP gateway and Waitress entry point."""

import functools
import hmac
import io
import logging
import os
import sqlite3
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "lib/vendor"
# 优先使用当前 Python 环境或虚拟环境中的依赖，仅在离线打包场景下追加 lib/vendor。
if VENDOR.is_dir() and str(VENDOR) not in sys.path:
    sys.path.append(str(VENDOR))

from flask import Flask, request, g, jsonify, send_file, Response, abort
from werkzeug.exceptions import HTTPException
from waitress import serve
import store
import ingest
import codec


@functools.lru_cache(maxsize=4)
def _load_province_prefixes(regions_uri):
    """按 2 位省级编码缓存省级名称前缀（进程级缓存，避免每次建应用全表扫描）。"""
    db = sqlite3.connect(regions_uri, uri=True)
    try:
        rows = db.execute(
            "SELECT substr(code,1,2) pfx, province FROM regions GROUP BY pfx, province"
        ).fetchall()
        return tuple((r[1], r[0]) for r in rows)
    finally:
        db.close()


# 组装一套独立服务。数据库路径由调用方提供，测试可用临时库。
def create_app(path, days=180, key="", demo=False):
    if not 1 <= days <= 36500:
        raise ValueError("保留天数范围 1 至 36500")
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=25 * 1024**2, MAX_FORM_PARTS=50)
    app.json.ensure_ascii = False
    store.init(path)

    # 按只读区划库路径缓存省级前缀，进程内只扫描一次。
    province_prefixes = _load_province_prefixes(
        store.regions_db_path().as_uri() + "?mode=ro&immutable=1"
    )

    @functools.lru_cache(maxsize=256)
    def lookup_regions(regions_key, q):
        db = store.connect(path)
        try:
            # 半角冒号紧随数字 9，用它构造前缀范围的开区间上界。
            if q.isascii() and q.isdigit():
                rs = db.execute(
                    "SELECT * FROM geo.regions WHERE code>=? AND code<? LIMIT 30",
                    (q, q + ":"),
                )
                return tuple(dict(r) for r in rs)

            compact = q.replace(" ", "")
            tokens = [t for t in q.split() if t]
            matched_prov = next(
                ((name, code) for name, code in province_prefixes if compact.startswith(name)),
                None,
            )
            range_sql = "code>=? AND code<? AND " if matched_prov else ""
            range_params = [matched_prov[1], matched_prov[1] + ":"] if matched_prov else []

            # 1) 优先按空格分词直接匹配 location（不调用 replace，速度快且支持跨层级空格检索）。
            if tokens:
                cond = " AND ".join("instr(location,?)>0" for _ in tokens)
                rows = db.execute(
                    f"SELECT * FROM geo.regions WHERE {range_sql}{cond} LIMIT 30",
                    range_params + tokens,
                ).fetchall()
                if rows:
                    return tuple(dict(r) for r in rows)

            # 2) 若带省名且跳过地市名（如“青海省玛多县”），去掉省名后在省级范围内匹配剩余关键词。
            if matched_prov:
                rest = compact[len(matched_prov[0]) :]
                if rest:
                    rows = db.execute(
                        "SELECT * FROM geo.regions WHERE code>=? AND code<? AND instr(replace(location,' ',''),?)>0 LIMIT 30",
                        (matched_prov[1], matched_prov[1] + ":", rest),
                    ).fetchall()
                    if rows:
                        return tuple(dict(r) for r in rows)

            # 3) 兜底：整串去空格匹配。
            rows = db.execute(
                f"SELECT * FROM geo.regions WHERE {range_sql}instr(replace(location,' ',''),?)>0 LIMIT 30",
                range_params + [compact],
            ).fetchall()
            return tuple(dict(r) for r in rows)
        finally:
            db.close()

    # 静态资源不占数据库连接。业务请求先检查来源和令牌，通过后再打开连接。
    @app.before_request
    def prepare():
        if not request.path.startswith("/api/"):
            return
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            abort(403)
        if request.method not in ("GET", "HEAD") and request.headers.get("Origin") not in (
            None,
            request.host_url.rstrip("/"),
        ):
            abort(403)
        if (
            key
            and request.path != "/api/health"
            and not hmac.compare_digest(
                request.headers.get("Authorization", "").encode(),
                ("Bearer " + key).encode(),
            )
        ):
            abort(401)
        g.db = store.connect(path)

    # 无论视图正常返回还是抛出异常，都要释放当前请求的连接。
    @app.teardown_request
    def close(error):
        if hasattr(g, "db"):
            g.db.close()

    # 业务接口禁缓存；静态底图（如 9.78 MB atlas.json）允许本地缓存避免每次重载重下。
    @app.after_request
    def headers(res):
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'"
        )
        if request.path.startswith("/static/"):
            res.headers["Cache-Control"] = "public, max-age=86400"
        elif request.path.startswith("/api/"):
            res.headers["Cache-Control"] = "no-store"
        else:
            res.headers["Cache-Control"] = "no-cache"
        return res

    # 区分格式错误与重复报送，客户端可据此决定修正输入还是查询已有记录。
    @app.errorhandler(ValueError)
    def invalid(exc):
        return jsonify(error=str(exc)), 409 if isinstance(exc, store.Conflict) else 400

    @app.errorhandler(HTTPException)
    def failed(exc):
        return jsonify(
            error={
                404: "记录或路径不存在",
                413: "单次请求最多 25 MiB",
                415: "请使用 application/json 格式提交",
                401: "请输入访问令牌",
                403: "跨站请求被拒绝",
                400: "请求格式错误",
            }.get(exc.code, exc.name)
        ), exc.code

    @app.errorhandler(Exception)
    def server_error(exc):
        logging.exception("unhandled exception on %s", request.path)
        if request.path.startswith("/api/"):
            return jsonify(error="服务器内部错误，请查看日志"), 500
        return "服务器内部错误", 500

    # 拒绝数组或标量，保证调用方能按字段名取值。
    def body():
        value = request.get_json()
        if not isinstance(value, dict):
            raise ValueError("请提交 JSON 对象")
        return value

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    # 同时探测区划库和业务库。空表也允许通过检查。
    @app.get("/api/health")
    def health():
        g.db.execute("SELECT code FROM geo.regions LIMIT 1").fetchone()
        g.db.execute("SELECT id FROM reports LIMIT 1").fetchone()
        return jsonify(status="ok", version="2.0")

    @app.get("/api/config")
    def config():
        return jsonify(**codec.BOOK, days=days, demo=demo)

    # 查找候选区划。数字走索引范围，中文地名按省级范围/快速包含查询并缓存。
    @app.get("/api/regions")
    def regions():
        q = request.args.get("q", "").strip()
        if not 2 <= len(q) <= 40:
            raise ValueError("请输入 2 至 40 位区划前缀或地名")
        return jsonify(list(lookup_regions(str(store.regions_db_path()), q)))

    # 两种输入共用解码检查，生成编码后同样要验证时间、区划和指标。
    @app.post("/api/codec")
    def translate():
        data = body()
        return jsonify(
            codec.decode(data["id"] if "id" in data else codec.encode(data), g.db)
        )

    # 列表请求只读。新增文字只取 ID 和描述，其他信息从编码推导。
    @app.route("/api/reports", methods=["GET", "POST"])
    def reports():
        if request.method == "GET":
            return jsonify(store.search(g.db, request.args))
        data = body()
        return jsonify(
            inserted=store.insert(
                g.db, [dict(id=data.get("id"), desc=data.get("desc", ""), geo=data.get("geo"))]
            )
        ), 201

    # 同名 file 字段可能出现多次。整批解析完成后只调用一次入库操作。
    @app.post("/api/import")
    def upload():
        files = request.files.getlist("file")
        if not files:
            raise ValueError("请上传文件")
        if request.form.get("mode") == "media":
            items = [
                ingest.media(f.filename, f.read(), request.form.get("desc", ""))
                for f in files
            ]
        elif len(files) == 1:
            items = ingest.spreadsheet(files[0])
        else:
            raise ValueError("表格每次限一个文件")
        return jsonify(inserted=store.insert(g.db, items)), 201

    # 允许更正说明或位置，保留编码与入库时间。删除整行时附件与空间记录级联删除。
    @app.route("/api/reports/<code>", methods=["GET", "PATCH", "DELETE"])
    def report(code):
        db = g.db
        if request.method == "GET":
            row = db.execute(
                "SELECT " + store.COLS + " FROM reports WHERE id=?", (code,)
            ).fetchone()
            if row is None:
                abort(404)
            return jsonify(**dict(row), geo=store.get_geo(db, code))
        with store.write_tx(db):
            if request.method == "PATCH":
                data = body()
                if "desc" not in data and "geo" not in data:
                    raise ValueError("请提交说明或位置")
                desc = store.description(data["desc"]) if "desc" in data else None
                n = db.execute(
                    "UPDATE reports SET desc=COALESCE(?,desc) WHERE id=?",
                    (desc, code),
                ).rowcount
            else:
                n = db.execute("DELETE FROM reports WHERE id=?", (code,)).rowcount
            if not n:
                abort(404)
            if request.method == "PATCH" and "geo" in data:
                store.set_geo(db, code, data["geo"])
            store.log(db, request.method.lower(), code, 1)
        if request.method == "DELETE":
            return jsonify(deleted=1)
        return jsonify(updated=1)

    # 只在取件时读取二进制内容。其他类文件强制下载，预览由浏览器处理。
    @app.get("/api/files/<code>")
    def file(code):
        row = g.db.execute(
            "SELECT payload,mime,ext FROM reports WHERE id=? AND ext IS NOT NULL", (code,)
        ).fetchone()
        if not row:
            abort(404)
        return send_file(
            io.BytesIO(row[0]),
            mimetype=row[1],
            download_name=code + "." + row[2],
            as_attachment=code[29] == "4" or request.args.get("download") == "1",
        )

    # 使用当前筛选条件，忽略页码，避免只导出用户正在看的十条。
    @app.get("/api/export")
    def export():
        return Response(
            ingest.export(store.search(g.db, request.args, True)),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=mshd.csv"},
        )

    @app.get("/api/audit")
    def audit():
        return jsonify(
            [
                dict(r)
                for r in g.db.execute("SELECT * FROM audit ORDER BY seq DESC LIMIT 100")
            ]
        )

    # 手动清理要求显式确认，和定时清理使用同一时间边界。
    @app.post("/api/expire")
    def expire():
        if body().get("confirm") is not True:
            raise ValueError("请确认清理")
        return jsonify(expired=store.expire(g.db, days))

    return app


def _parse_int_env(name, default):
    raw = os.getenv(name, str(default))
    try:
        return int(raw)
    except ValueError:
        sys.exit(f"环境变量 {name} 必须是整数，当前值: {raw!r}")


# 读取本次进程的部署配置。演示模式单独建库，不接触正式记录。
def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    host = os.getenv("MSHD_HOST", "127.0.0.1")
    port = _parse_int_env("MSHD_PORT", 8066)
    days = _parse_int_env("MSHD_DAYS", 180)
    key = os.getenv("MSHD_TOKEN", "")
    if host not in ("localhost", "127.0.0.1", "::1") and len(key) < 24:
        sys.exit("网络部署请设置至少 24 字符的 MSHD_TOKEN")
    demo = "--demo" in sys.argv
    custom_db = os.getenv("MSHD_DB", "").strip()
    if custom_db and not demo:
        path = Path(custom_db).resolve()
    else:
        path = ROOT / "data" / ("demo.db" if demo else "reports.db")
    app = create_app(path, days, key, demo)
    if demo:
        import seed

        seed.load(path)
    else:
        # 演示库保留固定演练样本，仅对正式库启用启动与周期自动淘汰。
        stop_event = threading.Event()

        def clean():
            db = store.connect(path)
            try:
                store.expire(db, days)
            finally:
                db.close()

        def timer():
            while not stop_event.wait(600):
                try:
                    clean()
                except Exception:
                    logging.exception("expiry failed")

        clean()
        threading.Thread(target=timer, daemon=True).start()

    print(f"MSHD 2.0   http://{host}:{port}   {path.name}", flush=True)
    serve(app, host=host, port=port, threads=8, max_request_body_size=26 * 1024**2)


if __name__ == "__main__":
    main()
