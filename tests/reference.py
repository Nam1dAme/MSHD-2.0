"""Executable translation of the module pseudocode for differential checks.
Happy paths only. This independent in-memory model is not the serving code.
"""

from datetime import datetime
from collections import Counter
from ingestion_service import codec


# 按各段长度移动游标，用另一种拆分方法核对固定切片。
def split(code):
    pos = 0
    fields = []
    for width in (12, 14, 3, 1, 1, 2, 3):
        fields.append(code[pos : pos + width])
        pos += width
    area, date, src, form, kind, sub, metric = fields
    return (
        area,
        datetime.strptime(date, "%Y%m%d%H%M%S").isoformat(" "),
        codec.SOURCES[src],
        codec.CARRIERS[form],
        codec.CATEGORIES[kind],
        codec.TYPES[kind][int(sub) - 1],
        codec.METRICS[kind][int(metric) - 1],
    )


def ingest(rows, files):
    items = {key: value for key, value in rows}
    for name, content in files:
        items[name.rsplit(".", 1)[0]] = content
    return items


def change(records, batch, stamp):
    if batch.keys() & records.keys():
        raise ValueError("duplicate")
    return {**records, **{k: (v, stamp) for k, v in batch.items()}}


def query(records, category):
    return {key: split(key) for key in sorted(records) if key[30] == category}


def chart(decoded):
    return dict(Counter(r[4] for r in decoded.values()))


# 只保留晚于截止秒的记录，与数据库删除条件互补。
def purge(records, cutoff):
    return {key: row for key, row in records.items() if row[1] > cutoff}
