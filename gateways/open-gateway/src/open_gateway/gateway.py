"""开放网关装配：仅向外部请求方暴露开放分发服务的导出接口。

独立部署时在这里接入 API Key 验签、租户配额限流与字段脱敏责任链；
原型阶段沿用内部统一的 Bearer 校验，保证现有导出功能与响应不变。
"""

from __future__ import annotations

from flask import Flask

from open_distribution_service.api import bp as export_bp


def register_open_gateway(app: Flask) -> None:
    app.register_blueprint(export_bp)
