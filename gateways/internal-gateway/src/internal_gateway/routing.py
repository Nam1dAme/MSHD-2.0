"""内部网关路由装配：挂载各微服务入站接口与门户首页。"""

from __future__ import annotations

from flask import Flask, g, jsonify

from disaster_lifecycle_service.api import bp as lifecycle_bp
from iam_audit_service.api import bp as iam_bp
from ingestion_service.api import bp as ingestion_bp
from mshd_shared.config import VERSION
from open_gateway.gateway import register_open_gateway
from situation_analytics_service.api import bp as situation_bp
from standard_geo_service.api import bp as standard_geo_bp


def register_routes(app: Flask) -> None:
    """注册六大限界上下文的接口蓝图、开放网关与基础路由。"""
    for blueprint in (
        ingestion_bp,
        standard_geo_bp,
        lifecycle_bp,
        situation_bp,
        iam_bp,
    ):
        app.register_blueprint(blueprint)
    register_open_gateway(app)

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    @app.get("/reference")
    def reference():
        return app.send_static_file("reference.html")

    @app.get("/api/health")
    def health():
        """同时探测只读区划库与业务库。"""
        g.db.execute("SELECT code FROM geo.regions LIMIT 1").fetchone()
        g.db.execute("SELECT id FROM reports LIMIT 1").fetchone()
        return jsonify(status="ok", version=VERSION)
