"""对外数据输出接口（/api/export），经开放网关暴露。"""

from __future__ import annotations

from flask import Blueprint, Response, g, request

from open_distribution_service.export_worker.exporters.csv_exporter import export
from open_distribution_service.export_worker.exporters.excel_exporter import export as export_excel
from situation_analytics_service.topic_search.query import search

bp = Blueprint("open_distribution", __name__, url_prefix="/api")


@bp.get("/export")
def export_csv():
    """按当前筛选条件导出全部命中记录，默认保持 CSV 格式。"""
    output = request.args.get("format", "csv")
    if output == "xlsx":
        return Response(
            export_excel(search(g.db, request.args, True)),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=mshd.xlsx"},
        )
    if output != "csv":
        raise ValueError("导出格式应为 csv 或 xlsx")
    return Response(
        export(search(g.db, request.args, True)),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=mshd.csv"},
    )
