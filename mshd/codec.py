"""MSHD 2.0 一体化 36 位编码字典与编解码核心。所有编码在接口边界均保持为字符串。"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

# 字典键均保留为字符串。来源子类存在跳号，不能用数组位置推算来源码。
GROUPS: dict[str, str] = {"1": "业务报送数据", "2": "泛在感知数据", "3": "其他数据"}
SOURCES: dict[str, str] = {
    "100": "前方地震应急指挥部",
    "101": "后方地震应急指挥部",
    "120": "应急指挥技术系统",
    "121": "社会服务工程应急救援系统",
    "140": "危险区预评估工作组",
    "141": "地震应急指挥技术协调组",
    "142": "震后政府信息支持工作项目组",
    "180": "灾情快速上报接收处理系统",
    "181": "地方地震局应急信息服务相关技术系统",
    "199": "其他业务报送",
    "200": "互联网感知",
    "201": "通信网感知",
    "202": "舆情网感知",
    "203": "电力系统感知",
    "204": "交通系统感知",
    "205": "其他泛在感知",
    "300": "其他数据",
}
CARRIERS: dict[str, str] = dict(zip("01234", ["文字", "图像", "音频", "视频", "其他"]))
CATEGORIES: dict[str, str] = dict(
    zip("12345", ["震情", "人员伤亡及失踪", "房屋破坏", "生命线工程灾情", "次生灾害"])
)
# 子类和指标在各自大类中从 1 起编号。调整顺序会改变既有编码的语义解释。
TYPES: dict[str, list[str]] = {
    "1": ["震情信息"],
    "2": ["死亡", "受伤", "失踪"],
    "3": ["土木", "砖木", "砖混", "框架", "其他"],
    "4": ["交通", "供水", "输油", "燃气", "电力", "通信", "水利"],
    "5": ["崩塌", "滑坡", "泥石流", "岩溶塌陷", "地裂缝", "地面沉降", "其他"],
}
METRICS: dict[str, list[str]] = {
    "1": ["地理位置", "时间", "震级", "震源深度", "烈度"],
    "2": ["受灾人数", "受灾程度"],
    "3": ["一般损坏面积", "严重损坏面积", "受灾程度"],
    "4": ["受灾设施数", "受灾范围", "受灾程度"],
    "5": ["灾害损失", "灾害范围", "受灾程度"],
}


def load_extra_sources(path: Path | None = None) -> None:
    """可选从外部 JSON 扩展数据来源（响应“将来可扩展更多数据来源”需求）。"""
    raw = str(path) if path else os.getenv("MSHD_EXTRA_SOURCES", "").strip()
    if not raw:
        return
    cfg_path = Path(raw)
    if not cfg_path.is_file():
        return
    payload = json.loads(cfg_path.read_text(encoding="utf8"))
    for key, label in payload.get("groups", {}).items():
        if isinstance(key, str) and len(key) == 1 and key.isascii() and key.isdigit():
            GROUPS[key] = str(label)
    for key, label in payload.get("sources", {}).items():
        if (
            isinstance(key, str)
            and len(key) == 3
            and key.isascii()
            and key.isdigit()
            and key[0] in GROUPS
        ):
            SOURCES[key] = str(label)


load_extra_sources()

BOOK: dict[str, Any] = dict(
    groups=GROUPS,
    sources=SOURCES,
    carriers=CARRIERS,
    categories=CATEGORIES,
    types=TYPES,
    metrics=METRICS,
)


def encode(parts: dict[str, Any]) -> str:
    """按定宽顺序拼接 7 段数字字段，调用方应继续通过 decode 校验组合合法性。"""
    keys = ("region", "time", "source", "carrier", "category", "subtype", "metric")
    for key, width in zip(keys, (12, 14, 3, 1, 1, 2, 3)):
        val = parts.get(key)
        if not isinstance(val, str) or len(val) != width or not (val.isascii() and val.isdigit()):
            raise ValueError(f"{key} 需要 {width} 位数字字符串")
    return "".join(parts[k] for k in keys)


def decode(code: Any, db: sqlite3.Connection) -> dict[str, str]:
    """将 36 位一体化编码还原为语义字典；未知区划、非法日期或越界组合抛出 ValueError。"""
    if not isinstance(code, str) or not re.fullmatch("[0-9]{36}", code):
        raise ValueError("ID 必须是 36 位数字文本，Excel 请使用文本格式")
    # 前 26 位确定一次地震事件；来源、载体与灾情码区分同一事件的不同报送。
    region, date_str, src, carrier = code[:12], code[12:26], code[26:29], code[29]
    cat, sub, metric = code[30], int(code[31:33]), int(code[33:])
    try:
        occurred = datetime.strptime(date_str, "%Y%m%d%H%M%S").isoformat(" ")
    except ValueError:
        raise ValueError("震情时间无效，请检查年月日时分秒") from None
    if src not in SOURCES or carrier not in CARRIERS:
        raise ValueError("来源码或载体码未定义")
    # 先排除 0，再减 1 查表，防止 Python 把负下标解释为末项。
    if (
        cat not in TYPES
        or not 1 <= sub <= len(TYPES[cat])
        or not 1 <= metric <= len(METRICS[cat])
    ):
        raise ValueError("灾情大类、子类或指标组合无效")
    # 保存当次查得的完整地名，历史展示不再依赖外部区划库变更。
    match = db.execute(
        "SELECT province,location FROM geo.regions WHERE code=?", (region,)
    ).fetchone()
    if not match:
        raise ValueError("区划表中没有该 12 位地理码")
    return dict(
        id=code,
        region=region,
        province=match[0],
        location=match[1],
        occurred=occurred,
        source=src,
        source_group=GROUPS[src[0]],
        origin=SOURCES[src],
        carrier=carrier,
        form=CARRIERS[carrier],
        category=cat,
        kind=CATEGORIES[cat],
        subtype=TYPES[cat][sub - 1],
        metric=METRICS[cat][metric - 1],
    )
