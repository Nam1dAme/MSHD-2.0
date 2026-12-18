"""多源数据接入与解码服务（ingestion-service）。

承接文件批量导入与实时报送接入，执行 36 位一体化编码校验解码并投递标准事件。
"""

from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "migrations" / "001_import.sql"
