"""灾情全周期核心治理服务（disaster-lifecycle-service）。

灾情数据的唯一事实来源：聚合根幂等入库、历史修订、时效淘汰与操作血缘。
"""

from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "migrations" / "001_lifecycle.sql"
HISTORY_SCHEMA_PATH = SCHEMA_PATH.with_name("002_history.sql")
