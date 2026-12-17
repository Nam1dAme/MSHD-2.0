"""灾情主表对外查询列清单（写模型与读模型共用）。"""

COLS = (
    "id,region,province,location,occurred,source,source_group,origin,"
    "carrier,form,category,kind,subtype,metric,desc,received,ext,mime"
)
