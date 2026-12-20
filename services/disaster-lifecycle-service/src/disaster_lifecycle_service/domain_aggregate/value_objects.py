"""指标描述与空间位置值对象校验。"""

from __future__ import annotations

import math
from typing import Any

from mshd_shared.config import MAX_DESC


def description(value: Any) -> str:
    """校验指标描述文本，允许空字符串，拒绝空字符与超长输入。"""
    if not isinstance(value, str) or len(value) > MAX_DESC or "\x00" in value:
        raise ValueError(f"指标描述应为 0 至 {MAX_DESC} 字文本")
    return value.strip()


def validate_geo(geo: Any) -> tuple[float, float, list[float]]:
    """校验可选 WGS84 坐标与最多三层递增半径（单位：千米）。"""
    if not isinstance(geo, dict) or geo.keys() - {"lon", "lat", "radii"}:
        raise ValueError("位置仅接受 lon、lat 和 radii")
    lon, lat, radii = geo.get("lon"), geo.get("lat"), geo.get("radii", [])

    def number(x: Any) -> bool:
        return type(x) in (int, float) and -1000 <= x <= 1000 and math.isfinite(x)

    if not (number(lon) and -180 <= lon <= 180 and number(lat) and -85 <= lat <= 85):
        raise ValueError("经度应在 ±180° 内，纬度应在 ±85° 内")
    if not isinstance(radii, list) or len(radii) > 3 or not all(
        number(r) and r > (radii[i - 1] if i else 0) for i, r in enumerate(radii)
    ):
        raise ValueError("半径须为从小到大的正数，最多三层且不超过 1000 千米")
    return lon, lat, radii
