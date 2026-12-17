"""Rebuild the immutable lookup from the course workbook."""

import sys, sqlite3, hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "lib/vendor"
if VENDOR.is_dir():
    sys.path.append(str(VENDOR))
import xlrd


# 逐张读取课程工作簿，先构建临时区划库，再替换发布文件。
def build(path):
    book = xlrd.open_workbook(str(path), on_demand=True)
    tmp = ROOT / "tmp/regions.new"
    tmp.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(tmp)
    db.execute("DROP TABLE IF EXISTS regions")
    db.execute(
        "CREATE TABLE regions(code TEXT PRIMARY KEY,province TEXT NOT NULL,location TEXT NOT NULL) WITHOUT ROWID"
    )
    report = dict(
        source=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(), sheets={}
    )
    for name in book.sheet_names():
        sheet = book.sheet_by_name(name)
        n = 0
        for i in range(sheet.nrows):
            code, *fields = sheet.row_values(i)[:6]
            if code == "id" or not code:
                continue
            if isinstance(code, float):
                code = str(int(code))
            code = code.strip()
            if len(code) != 12 or not (code.isascii() and code.isdigit()):
                raise ValueError((name, i, code))
            db.execute(
                "INSERT OR IGNORE INTO regions VALUES(?,?,?)",
                (code, fields[0], " ".join(str(x).strip() for x in fields if x)),
            )
            n += 1
        # 一张表处理完就释放内存，不同时持有九张大表。
        book.unload_sheet(name)
        report["sheets"][name] = n
        print(name, n, flush=True)
    # 比较各表行数之和与唯一主键数，可发现被忽略的重复区划。
    report["unique"] = db.execute("SELECT count(*) FROM regions").fetchone()[0]
    report["sample"] = db.execute(
        "SELECT * FROM regions WHERE code='632626200206'"
    ).fetchone()
    report["prefix"] = db.execute(
        "SELECT * FROM regions WHERE code LIKE '632626%' LIMIT 1"
    ).fetchone()
    report["check"] = db.execute("PRAGMA integrity_check").fetchone()[0]
    db.commit()
    db.close()
    print(report)
    tmp.replace(ROOT / "data/regions.db")
    (ROOT / "evidence/regions.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]))
