"""统一时钟入口，测试可通过 mshd_shared.clock.time.time 固定时间。"""

import time


def now() -> int:
    """当前 Unix 时间戳（秒）。"""
    return int(time.time())
