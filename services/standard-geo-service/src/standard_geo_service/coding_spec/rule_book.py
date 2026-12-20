"""MSHD 2.0 一体化 36 位编码规则字典（编码规范的权威元数据）。

所有编码在接口边界均保持为字符串。字典键均保留为字符串，来源子类存在跳号，
不能用数组位置推算来源码。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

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
