"""Editable, offline UML and design figures."""

from pathlib import Path
from html import escape

D = Path(__file__).resolve().parents[2] / "docs/fig"
ink = "#14374b"
teal = "#00796e"


# 每张图重建 SVG 元素列表，避免上张图的箭头和文字残留。
def begin(height):
    global parts
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {height}" width="1000" height="{height}" font-family="Microsoft YaHei, sans-serif" fill="{ink}"><defs><marker id="a" markerWidth="8" markerHeight="7" refX="7" refY="3.5" orient="auto"><path d="M0 0L7 3.5 0 7Z" fill="#517287"/></marker></defs>'
    ]


def save(name):
    (D / (name + ".svg")).write_text("".join(parts) + "</svg>", encoding="utf8")


def text(x, y, value, size=19, color=ink):
    parts.append(
        f'<text x="{x}" y="{y + size * 0.34}" fill="{color}" font-size="{size}" text-anchor="middle">{escape(value)}</text>'
    )


def line(x, y, x2, y2, arrow=False, dash=False):
    a = 'marker-end="url(#a)"' if arrow else ""
    d = 'stroke-dasharray="6 5"' if dash else ""
    parts.append(
        f'<line x1="{x}" y1="{y}" x2="{x2}" y2="{y2}" {a} {d} stroke="#517287" stroke-width="2"/>'
    )


def box(x, y, w, h, value="", bg="#edf5f9", color=ink, size=20):
    parts.append(
        f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" rx="10" fill="{bg}" stroke="#adcad4"/>'
    )
    if value:
        text(x, y, value, size, color)


def usecase():
    begin(608)
    box(500, 302, 585, 590, bg="#f6fafc")
    text(500, 34, "MSHD 2.0 系统边界", 20, teal)

    def actor(x, y, name):
        parts.append(
            f'<circle cx="{x}" cy="{y - 28}" r="13" stroke="{ink}" stroke-width="2" fill="white"/>'
        )
        line(x, y - 15, x, y + 18)
        line(x - 27, y - 2, x + 27, y - 2)
        for i in (-1, 1):
            line(x, y + 18, x + i * 23, y + 44)
        text(x, y + 69, name)

    for x, y, name, cases in [
        (87, 126, "上报系统", [0, 1]),
        (87, 430, "管理人员", [2, 3, 4, 5, 6]),
        (912, 145, "研判人员", [1, 2, 3, 6]),
        (912, 410, "请求系统", [2, 4]),
    ]:
        actor(x, y, name)
        for i in cases:
            line(x + (27 if x < 500 else -27), y - 2, 344 if x < 500 else 656, 85 + 76 * i)
    for i, value in enumerate(
        [
            "UC01  接入灾情",
            "UC02  编码与解码",
            "UC03  条件检索",
            "UC04  图表与详情",
            "UC05  导出与取件",
            "UC06  维护与清理",
            "UC07  地图研判",
        ]
    ):
        y = 85 + 76 * i
        parts.append(
            f'<ellipse cx="500" cy="{y}" rx="156" ry="30" fill="white" stroke="{teal}" stroke-width="2"/>'
        )
        text(500, y, value)
    save("usecase")


# 参与方按列排列，消息顺序决定纵坐标，返回消息使用虚线。
def sequence(name, actors, events):
    begin(104 + len(events) * 58)
    xs = [120 + i * 760 / (len(actors) - 1) for i in range(len(actors))]
    for x, title in zip(xs, actors):
        box(x, 35, 202, 51, title, teal, "white")
        line(x, 61, x, 91 + len(events) * 58, False, True)
    for i, (a, b, label) in enumerate(events):
        y = 109 + i * 58
        line(xs[a], y, xs[b], y, True, a > b)
        text((xs[a] + xs[b]) / 2, y - 18, str(i + 1) + "  " + label, 18)
    save(name)


# 分别绘制分层结构、模块分解和数据库关系。
def structure():
    begin(366)
    for y, title, desc in [
        (41, "访问层", "浏览器  /  上报客户端  /  下游请求方"),
        (135, "接口层", "Waitress  →  Flask  ·  鉴权、解析、错误映射"),
        (229, "业务层", "文件适配  →  字典校验  →  事务、统计、淘汰"),
        (323, "存储层", "SQLite 主库  ·  只读区划库  ·  离线快照"),
    ]:
        box(130, y, 206, 62, title, teal, "white")
        box(621, y, 700, 62, desc)
        if y < 323:
            line(621, y + 31, 621, y + 63, True)
    save("architecture")
    begin(345)
    box(500, 35, 440, 60, "MSHD 2.0  工作分解", teal, "white")
    line(500, 65, 500, 96)
    line(165, 96, 835, 96)
    for i, group in enumerate(["数据接入", "业务处理", "信息服务"]):
        x = 165 + i * 335
        line(x, 96, x, 124)
        box(x, 151, 290, 54, group)
        for j, t in enumerate(
            [
                ["M1  数据适配", "M2  一体化编解码"],
                ["M3  记录维护", "M4  时效与审计"],
                ["M5  检索与输出", "M6  可视化交互"],
            ][i]
        ):
            line(x - 135, 178, x - 135, 224 + j * 72)
            line(x - 135, 224 + j * 72, x - 104, 224 + j * 72)
            box(x + 21, 224 + j * 72, 250, 53, t, "#f1faf7")
    save("wbs")
    begin(470)
    # 上排: regions(左) -> reports(中) -> audit(右)；下排中: report_geo(关联 reports)。
    for x, y_top, label, fields in [
        (132, 12, "regions  区划", ["PK  code", "province", "location"]),
        (
            500,
            12,
            "reports  灾情",
            ["PK  id", "region  逻辑引用", "occurred / received", "desc / payload"],
        ),
        (868, 12, "audit  操作", ["PK  seq", "target  可空", "action / amount", "stamp"]),
    ]:
        box(x, y_top + 138, 246, 276, bg="#f8fbfd")
        box(x, y_top + 30, 246, 60, label, teal, "white")
        for i, f in enumerate(fields):
            text(x, y_top + 92 + i * 47, f, 19)
    # 下方绘制 report_geo 空间信息实体（与 reports 1 : 0..1 级联删除）。
    box(500, 398, 520, 114, bg="#f8fbfd")
    box(500, 362, 520, 44, "report_geo  空间信息", teal, "white", 19)
    text(500, 404, "PK/FK  report_id  →  reports.id (ON DELETE CASCADE)", 17)
    text(500, 434, "lon / lat  (WGS84)    ·    radii (JSON)    ·    simulated", 17)
    line(255, 150, 377, 150)
    line(623, 150, 745, 150, False, True)
    line(500, 288, 500, 340)
    text(315, 122, "归属")
    text(315, 176, "1 : N")
    text(684, 122, "留痕")
    text(684, 176, "0..1 : N")
    text(566, 314, "空间 1 : 0..1", 17)
    save("er")


def main():
    D.mkdir(parents=True, exist_ok=True)
    usecase()
    structure()
    sequence(
        "overall",
        ["上报端", "接口与业务", "数据库", "分析端"],
        [
            (0, 1, "表格或命名附件"),
            (1, 2, "按地理码查区划"),
            (2, 1, "返回地名"),
            (1, 2, "写记录和审计"),
            (2, 1, "提交事务"),
            (1, 0, "返回接入数量"),
            (3, 1, "发送筛选条件"),
            (1, 2, "同一快照聚合"),
            (2, 1, "明细与分布"),
            (1, 3, "呈现图表与详情"),
        ],
    )
    sequence(
        "m1",
        ["报送客户端", "导入接口", "适配器", "存储服务"],
        [
            (0, 1, "上传 multipart"),
            (1, 2, "依据模式分流"),
            (2, 1, "候选记录列表"),
            (1, 3, "提交整批候选项"),
            (3, 1, "写入数或错误"),
            (1, 0, "返回 HTTP 状态"),
        ],
    )
    sequence(
        "m2",
        ["编码工具", "接口", "编解码器", "区划库"],
        [
            (0, 1, "提交字段或 ID"),
            (1, 2, "组码并校验"),
            (2, 3, "精确查询地理码"),
            (3, 2, "省份和全地址"),
            (2, 1, "语义投影"),
            (1, 0, "展示对应指标"),
        ],
    )
    sequence(
        "m3",
        ["操作员", "接口", "记录服务", "业务库"],
        [
            (0, 1, "修改说明或位置"),
            (1, 2, "校验文本与坐标半径"),
            (2, 3, "按 ID 更新记录与空间表"),
            (3, 2, "返回影响行数"),
            (2, 3, "写审计并提交"),
            (2, 1, "返回更新数"),
            (1, 0, "刷新原筛选结果"),
        ],
    )
    sequence(
        "m4",
        ["定时器", "清理服务", "业务库"],
        [
            (0, 1, "启动及每 600 秒触发"),
            (1, 2, "按入库时间阈值删除"),
            (2, 1, "返回删除数量"),
            (1, 2, "记录清理批次并裁剪旧日志"),
            (2, 1, "提交完成"),
            (1, 0, "返回数量或记录异常"),
        ],
    )
    sequence(
        "m5",
        ["请求系统", "查询接口", "条件构造器", "业务库"],
        [
            (0, 1, "请求列表、地图或导出"),
            (1, 2, "校验筛选条件"),
            (2, 1, "条件与绑定值"),
            (1, 3, "执行投影与范围聚合"),
            (3, 1, "有序结果集"),
            (1, 0, "JSON / CSV / 原件"),
        ],
    )
    sequence(
        "m6",
        ["研判人员", "浏览器", "查询接口", "业务库"],
        [
            (0, 1, "切换左侧分类或点选地图"),
            (1, 2, "重置页码并查询"),
            (2, 3, "聚合并读取明细与点位"),
            (3, 2, "一致快照"),
            (2, 1, "返回 JSON"),
            (1, 0, "图表、表格与地图联动"),
        ],
    )


if __name__ == "__main__":
    main()
