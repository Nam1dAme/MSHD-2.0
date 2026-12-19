"""导入错误目录：统一错误码、字段定位、说明与修复建议。

错误码规则：
- E1xx 编码解析与校验问题（36 位结构、时间、来源/载体、灾情组合、区划等）；
- E2xx 接入文件与载体解析问题（表格、表头、文件头魔数、行数/体积限制等）；
- E000 未归类错误。
"""

from __future__ import annotations

from typing import Any

DEFAULT_FIELD = "record"
DEFAULT_SUGGESTION = "请检查数据格式与内容后重试"

ERRORS: dict[str, dict[str, Any]] = {
    "E101": {
        "field": "id",
        "message": "ID 必须是 36 位数字文本，Excel 请使用文本格式",
        "suggestion": "请确认编码为 36 位 ASCII 数字文本；Excel 单元格请设为文本格式，避免科学计数法失真",
        "match": ("ID 必须是 36 位数字文本",),
    },
    "E102": {
        "field": "time",
        "message": "震情时间无效，请检查年月日时分秒",
        "suggestion": "请检查编码第 13~26 位是否为合法的 YYYYMMDDhhmmss 时间",
        "match": ("震情时间无效",),
    },
    "E103": {
        "field": "source/carrier",
        "message": "来源码或载体码未定义",
        "suggestion": "请核对第 27~29 位来源码与第 30 位载体码是否在编码字典内",
        "match": ("来源码或载体码未定义",),
    },
    "E104": {
        "field": "disaster-code",
        "message": "灾情大类、子类或指标组合无效",
        "suggestion": "请核对第 31~36 位：灾情大类、子类、指标必须符合字典联动规则",
        "match": ("灾情大类、子类或指标组合无效",),
    },
    "E105": {
        "field": "region",
        "message": "区划表中没有该 12 位地理码",
        "suggestion": "请核对编码前 12 位行政区划代码是否存在于只读区划库",
        "match": ("区划表中没有该 12 位地理码",),
    },
    "E106": {
        "field": "desc",
        "message": "指标描述应为 0 至 2000 字文本",
        "suggestion": "指标描述应为 0 至 2000 字文本且不能包含空字符",
        "match": ("指标描述应为",),
    },
    "E107": {
        "field": "carrier",
        "message": "非文字数据请使用文件接入",
        "suggestion": "载体位为 0 的文字报送请直接录入；图片/音频/视频/其他载体请通过文件上传接入",
        "match": ("非文字数据请使用文件接入",),
    },
    "E108": {
        "field": "geo",
        "message": "空间位置无效",
        "suggestion": "经度范围 ±180°、纬度范围 ±85°；半径须为从小到大递增的正数，最多三层且不超过 1000 千米",
        "match": ("位置仅接受", "经度应在", "纬度应在", "半径须为", "最多三层"),
    },
    "E109": {
        "field": "id",
        "message": "ID 重复，记录已存在",
        "suggestion": "该 36 位编码已存在，请核对是否重复报送，或通过单条接口修订已有记录",
        "match": ("ID 重复",),
    },
    "E110": {
        "field": "id",
        "message": "编码字段位数或格式错误",
        "suggestion": "按 7 段字段组装编码时，各字段须为对应位数的 ASCII 数字字符串",
        "match": ("位数字字符串",),
    },
    "E201": {
        "field": "file",
        "message": "空文件或不支持的文件扩展名",
        "suggestion": "请确认文件非空，文件名主干为完整 36 位编码，扩展名为 png/jpg/gif/mp3/wav/mp4/webm/pdf/bin",
        "match": ("空文件或不支持的文件扩展名",),
    },
    "E202": {
        "field": "filename",
        "message": "文件名应为完整 ID，载体码必须匹配文件类型",
        "suggestion": "文件名主干须为完整 36 位编码，且第 30 位载体码（图像 1/音频 2/视频 3/其他 4）须与文件类型一致",
        "match": ("文件名应为完整 ID",),
    },
    "E203": {
        "field": "file",
        "message": "文件头与格式不符",
        "suggestion": "请确认文件内容与扩展名、载体类型一致，且文件未损坏",
        "match": ("文件头与格式不符",),
    },
    "E204": {
        "field": "file",
        "message": "表格没有数据行",
        "suggestion": "请检查表格是否为空，或表头下方是否存在有效数据行",
        "match": ("表格没有数据行",),
    },
    "E205": {
        "field": "header",
        "message": "前两列表头应为 id 和 desc（或 description）",
        "suggestion": "请将表格前两列表头设为 id 与 desc（兼容 description/描述/说明/灾情描述）",
        "match": ("前两列表头应为",),
    },
    "E206": {
        "field": "file",
        "message": "每批最多 1000 行",
        "suggestion": "请将表格拆分为每批不超过 1000 行后重新上传",
        "match": ("每批最多",),
    },
    "E207": {
        "field": "file",
        "message": "解压后工作簿超过 32 MiB",
        "suggestion": "请删除无关工作表/图片或拆分工作簿，使解压后大小不超过 32 MiB",
        "match": ("解压后工作簿超过",),
    },
    "E208": {
        "field": "file",
        "message": "请选择 CSV、XLS 或 XLSX 文件",
        "suggestion": "仅支持 .csv、.xls、.xlsx 三种表格扩展名",
        "match": ("请选择 CSV、XLS 或 XLSX 文件",),
    },
    "E209": {
        "field": "file",
        "message": "无法解析文件，请检查工作簿或 UTF-8/GB18030 编码",
        "suggestion": "请检查文件是否损坏；CSV 建议使用 UTF-8 或 GB18030 编码，或另存为 xlsx 后重试",
        "match": ("无法解析文件",),
    },
    "E210": {
        "field": "file",
        "message": "请上传文件",
        "suggestion": "请选择至少一个表格或媒体文件后再提交",
        "match": ("请上传文件",),
    },
    "E211": {
        "field": "file",
        "message": "表格每次限一个文件",
        "suggestion": "表格每次仅支持上传一个文件，多个表格请分批上传",
        "match": ("表格每次限一个文件",),
    },
    "E212": {
        "field": "record",
        "message": "没有可写入的数据",
        "suggestion": "上传文件中没有可导入的有效记录",
        "match": ("没有可写入的数据",),
    },
}

_MATCHERS = sorted(
    ((needle, code, spec) for code, spec in ERRORS.items() for needle in spec["match"]),
    key=lambda item: len(item[0]),
    reverse=True,
)


def make_issue(code: str, message: str | None = None, field: str | None = None) -> dict[str, str]:
    """按错误目录的默认说明构造一条问题项。"""
    spec = ERRORS.get(code)
    if spec is None:
        return {
            "error_code": "E000",
            "field": field or DEFAULT_FIELD,
            "message": message or "导入错误",
            "suggestion": DEFAULT_SUGGESTION,
        }
    return {
        "error_code": code,
        "field": field or str(spec["field"]),
        "message": message or str(spec["message"]),
        "suggestion": str(spec["suggestion"]),
    }


def classify_message(message: str) -> dict[str, str]:
    """把已有中文异常文本归类为 {error_code, field, suggestion}。"""
    text = str(message)
    for needle, code, spec in _MATCHERS:
        if needle in text:
            return {
                "error_code": code,
                "field": str(spec["field"]),
                "suggestion": str(spec["suggestion"]),
            }
    return {
        "error_code": "E000",
        "field": DEFAULT_FIELD,
        "suggestion": DEFAULT_SUGGESTION,
    }
