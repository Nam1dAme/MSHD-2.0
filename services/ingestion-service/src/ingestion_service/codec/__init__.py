"""codec：36 位一体化编码校验解码引擎（管道-过滤器，纯内存、零 IO）。

对外统一导出编解码/校验入口及读取自 standard-geo-service 的字典快照，便于调用方按需使用。
"""

from standard_geo_service.coding_spec.rule_book import (
    BOOK,
    CARRIERS,
    CATEGORIES,
    GROUPS,
    METRICS,
    SOURCES,
    TYPES,
    load_extra_sources,
)

from ingestion_service.codec.engine import decode, diagnose, encode, validate

__all__ = [
    "BOOK",
    "CARRIERS",
    "CATEGORIES",
    "GROUPS",
    "METRICS",
    "SOURCES",
    "TYPES",
    "decode",
    "diagnose",
    "encode",
    "load_extra_sources",
    "validate",
]
