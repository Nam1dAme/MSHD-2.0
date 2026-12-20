"""Read-only comparison of the teacher's XLS and the repository region lookup."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sqlite3


def audit(workbook, existing, lookup_output=None):
    import xlrd

    book = xlrd.open_workbook(str(workbook), on_demand=True)
    report = {"workbook": workbook.name, "sha256": "", "sheets": {}}
    with workbook.open("rb") as stream:
        report["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    index = sqlite3.connect("file::memory:", uri=True)
    index.execute(
        "CREATE TABLE candidate(code TEXT PRIMARY KEY, province TEXT NOT NULL, "
        "location TEXT NOT NULL) WITHOUT ROWID"
    )
    index.execute("ATTACH DATABASE ? AS baseline", (existing.resolve().as_uri() + "?mode=ro",))
    try:
        for name in book.sheet_names():
            sheet = book.sheet_by_name(name)
            counts = Counter(rows=sheet.nrows)
            examples = []
            with index:
                for row in range(sheet.nrows):
                    cells = sheet.row_values(row, end_colx=min(sheet.ncols, 6))
                    cells += [""] * (6 - len(cells))
                    code, *names = cells
                    if isinstance(code, str) and code.strip().lower() == "id":
                        counts["header"] += 1
                        continue
                    if not any(value != "" for value in cells):
                        counts["empty_row"] += 1
                        continue
                    if isinstance(code, float) and code.is_integer():
                        code = str(int(code))
                    code = str(code).strip()
                    if not re.fullmatch(r"[0-9]{12}", code):
                        counts["invalid_code"] += 1
                        if len(examples) < 5:
                            examples.append(row + 1)
                        continue
                    names = [str(value).strip() for value in names]
                    for field, value in zip(("province", "city", "county", "town", "village"), names):
                        if not value:
                            counts[f"empty_{field}"] += 1
                    location = " ".join(value for value in names if value)
                    values = (names[0], location)
                    counts["valid_code_rows"] += 1
                    cursor = index.execute("INSERT OR IGNORE INTO candidate VALUES (?, ?, ?)", (code, *values))
                    if not cursor.rowcount:
                        counts["duplicates"] += 1
                        prev = index.execute(
                            "SELECT province, location FROM candidate WHERE code=?", (code,)
                        ).fetchone()
                        counts["conflicting_duplicates"] += int(prev != values)
            report["sheets"][name] = {**counts, "invalid_row_examples": examples}
            book.unload_sheet(name)
        queries = {
            "unique_workbook_codes": "SELECT COUNT(*) FROM candidate",
            "existing_codes": "SELECT COUNT(*) FROM baseline.regions",
            "only_in_workbook": "SELECT COUNT(*) FROM candidate c LEFT JOIN baseline.regions b USING(code) WHERE b.code IS NULL",
            "only_in_existing": "SELECT COUNT(*) FROM baseline.regions b LEFT JOIN candidate c USING(code) WHERE c.code IS NULL",
            "shared_codes_with_different_names": "SELECT COUNT(*) FROM candidate c JOIN baseline.regions b USING(code) WHERE c.province != b.province OR c.location != b.location",
        }
        report["comparison"] = {name: index.execute(sql).fetchone()[0] for name, sql in queries.items()}
        if lookup_output is not None:
            problems = ("invalid_code", "conflicting_duplicates", "empty_province")
            if not report["comparison"]["unique_workbook_codes"] or any(
                counts.get(problem, 0) for counts in report["sheets"].values() for problem in problems
            ):
                raise ValueError("Workbook contains missing or ambiguous region mappings")
            with index:
                index.execute("ALTER TABLE candidate RENAME TO regions")
            with lookup_output.open("xb"):
                pass
            copy = sqlite3.connect(lookup_output)
            try:
                index.backup(copy)
                report["lookup_quick_check"] = copy.execute("PRAGMA quick_check").fetchone()[0]
            finally:
                copy.close()
    finally:
        book.release_resources()
        index.close()
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("existing", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--lookup-output", type=Path, help="write an isolated lookup to a new file")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("audit report output already exists")
    result = audit(args.workbook, args.existing, args.lookup_output)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(result["comparison"])
