"""身份权限与全局审计服务（iam-audit-service）。

原型阶段实现访问令牌校验与全局操作审计日志（append-only），
RBAC 与行政区划数据域授权按架构设计后续补齐。
"""

from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "migrations" / "001_audit.sql"
