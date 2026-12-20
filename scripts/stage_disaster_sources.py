"""Extract reviewed observations from saved HTML into a staging CSV."""

import argparse
import csv
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def observations(source_dir, rules):
    for source in rules:
        matches = list(source_dir.glob(source["file"]))
        if len(matches) != 1:
            raise ValueError(f"Expected one source file matching {source['file']}")
        path = matches[0]
        raw = path.read_bytes()
        parser = Text()
        parser.feed(raw.decode(source.get("encoding", "utf-8-sig")))
        body = re.sub(r"\s+", " ", " ".join(parser.parts))
        for observation in source["observations"]:
            identifier, area, metric, unit, pattern = observation
            values = re.findall(pattern, body)
            if len(values) != 1:
                raise ValueError(f"{identifier}: expected one matching fact, got {len(values)}")
            yield {
                "observation_id": identifier,
                "earthquake": source["earthquake"],
                "area_as_reported": area,
                "as_of_local": source.get("as_of_local", ""),
                "publication_date": source.get("publication_date", ""),
                "metric": metric,
                "value_as_reported": values[0],
                "unit_as_reported": unit,
                "attribution": source["attribution"],
                "source_url": source["url"],
                "source_file": path.name,
                "source_sha256": hashlib.sha256(raw).hexdigest(),
                "mapping_status": "awaiting_contract",
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("rules", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rules = json.loads(args.rules.read_text(encoding="utf-8"))
    rows = list(observations(args.source_dir, rules))
    if not rows or len({r["observation_id"] for r in rows}) != len(rows):
        raise ValueError("Staging observations must be nonempty with unique IDs")
    with args.output.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} observations staged")


if __name__ == "__main__":
    main()
