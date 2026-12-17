"""把七篇 Markdown 逐篇排成 Word。只借用样例样式，不保留原文或图片。"""

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT = DOCS / "word"
BLACK = RGBColor(0, 0, 0)


def tag(parent, name, **attrs):
    el = OxmlElement("w:" + name)
    for key, value in attrs.items():
        el.set(qn("w:" + key), str(value))
    parent.append(el)
    return el


def font(run, size, bold=False, east="宋体", latin="Times New Roman"):
    run.font.name = latin
    run.font.size = Pt(size)
    run.font.color.rgb = BLACK
    run.bold = bold
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)


def paragraph(
    p,
    text,
    size=12,
    indent=0,
    align=Align.LEFT,
    bold=False,
    leading=18,
    before=0,
    after=3,
    east="宋体",
    latin="Times New Roman",
):
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Pt(indent)
    pf.left_indent = Pt(0)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = Pt(leading)
    tag(p._p.get_or_add_pPr(), "snapToGrid", val=0)
    font(
        p.add_run(
            text if latin == "Consolas" else text.replace("**", "").replace(chr(96), "")
        ),
        size,
        bold,
        east,
        latin,
    )
    return p


def field(p, code):
    run = p.add_run()
    font(run, 10)
    tag(run._r, "fldChar", fldCharType="begin")
    tag(run._r, "instrText").text = " " + code + " "
    tag(run._r, "fldChar", fldCharType="separate")
    tag(run._r, "fldChar", fldCharType="end")


def clean_template(ref):
    # 用原件副本提取中文标题、表格和字体样式，其他包部件来自干净的文档。
    sample = Document(ref)
    doc = Document()
    styles = doc.styles.element
    for old in list(styles):
        styles.remove(old)
    for item in list(sample.styles.element):
        styles.append(item)
    for name in ["Normal", "Title", "Heading 1", "Heading 2", "Heading 3"]:
        style = doc.styles[name]
        for element in style.element.xpath("./w:pPr/w:pBdr | ./w:pPr/w:numPr"):
            element.getparent().remove(element)
    sec = doc.sections[0]
    dim = sample.sections[-1]
    for key in (
        "page_width",
        "page_height",
        "left_margin",
        "right_margin",
        "top_margin",
        "bottom_margin",
        "header_distance",
        "footer_distance",
    ):
        setattr(sec, key, getattr(dim, key))
    return doc


def table(doc, data, meta=False):
    n = len(data[0])
    widths = {
        1: [100],
        2: [30, 70],
        3: [22, 35, 43],
        4: [13, 34, 41, 12],
        5: [13, 19, 15, 16, 37],
        6: [9, 16, 21, 15, 13, 26],
    }[n]
    if "需求" in data[0][0] and n == 4:
        widths = [30, 16, 18, 36]
    if n == 6 and "字段" not in data[0][1]:
        widths = [31, 14, 13, 14, 18, 10]
    if n == 4 and data[0][-1] == "结论":
        widths = [10, 37, 43, 10]
    elif n == 4 and data[0][0] != "需求" and "结果" not in data[0][-1]:
        widths = [19, 25, 30, 26]
    if data[0][0] in ["方法与路径", "接口", "路径"]:
        widths = [34, 31, 35]
    if data[0][0] == "位置" and n == 3:
        widths = [26, 31, 43]
    if meta:
        widths = [43, 57]
    tbl = doc.add_table(rows=0, cols=n)
    tbl.autofit = False
    total = 6.1 if meta else 14.58
    for col, pct in zip(tbl.columns, widths):
        col.width = Cm(total * pct / 100)
    borders = tag(tbl._tbl.tblPr, "tblBorders")
    for side in ("top", "bottom", "left", "right", "insideH", "insideV"):
        tag(borders, side, val="single", sz=5, color="404040")
    for i, cells in enumerate(data):
        assert len(cells) == n, cells
        row = tbl.add_row()
        pr = row._tr.get_or_add_trPr()
        tag(pr, "cantSplit")
        if i == 0 and n > 1 and not meta:
            tag(pr, "tblHeader")
        for j, (cell, text) in enumerate(zip(row.cells, cells)):
            cell.width = Cm(total * widths[j] / 100)
            tag(cell._tc.get_or_add_tcPr(), "vAlign", val="center")
            centered = n > 1 and (not i or meta or (n == 6 and j != 5))
            p = paragraph(
                cell.paragraphs[0],
                text,
                size=11 if n == 1 else 10.5 if n < 6 else 10,
                align=Align.CENTER if centered else Align.LEFT,
                bold=not i and not meta,
                leading=17 if n == 1 else 14,
                before=5 if n == 1 else 2,
                after=5 if n == 1 else 2,
            )
            if n == 1 and i < len(data) - 1:
                p.paragraph_format.keep_with_next = True
    return tbl


def front(doc, title, num):
    if num == 2:
        table(
            doc,
            [
                ["项目编号", "MSHD-2.0"],
                ["文档编号", "MSHD-SRS-02"],
                ["使用范围", "课程实验"],
            ],
            True,
        )
    for i, line in enumerate(["MSHD", title]):
        p = doc.add_paragraph(style="Title" if i == 1 else "Normal")
        paragraph(
            p,
            line,
            48 if len(line) <= 8 else 35,
            align=Align.CENTER,
            bold=True,
            leading=73,
            before=(98 if num == 2 else 160) if not i else 0,
            east="黑体",
        )
    for i, line in enumerate(["V2.0", "软件工程课程实践", "编写日期　2026 年 12 月 15 日"]):
        paragraph(
            doc.add_paragraph(),
            line,
            [16, 18, 12][i],
            align=Align.CENTER,
            bold=i < 2,
            leading=28,
            before=[35, 36, 91][i],
            east="黑体" if i < 2 else "宋体",
        )
    doc.add_section(WD_SECTION.NEW_PAGE)
    paragraph(
        doc.add_paragraph(),
        "目　录",
        18,
        align=Align.CENTER,
        bold=True,
        leading=28,
        after=12,
    )
    field(doc.add_paragraph(), r'TOC \o "1-2" \h \z')
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.header.is_linked_to_previous = False
    sec.footer.is_linked_to_previous = False
    tag(sec._sectPr, "pgNumType", start=1)
    p = paragraph(
        sec.header.paragraphs[0], "MSHD　" + title, 10, align=Align.RIGHT, leading=14
    )
    tag(
        tag(p._p.get_or_add_pPr(), "pBdr"),
        "bottom",
        val="single",
        sz=5,
        space=3,
        color="666666",
    )
    p = paragraph(sec.footer.paragraphs[0], "第 ", 10, align=Align.RIGHT, leading=14)
    field(p, "PAGE")
    font(p.add_run(" 页"), 10)


def figure(doc, src, caption):
    path = DOCS / src
    if path.suffix == ".svg":
        path = ROOT / "tmp/fig" / (path.stem + ".png")
    p = doc.add_paragraph()
    p.alignment = Align.CENTER
    pf = p.paragraph_format
    pf.line_spacing = 1.0
    pf.keep_with_next = True
    pf.space_before = pf.space_after = Pt(3)
    with Image.open(path) as image:
        width = min(
            10.6 if caption.startswith("图 3.1 青海") else 14.3,
            14.8 * image.width / image.height,
        )
    p.add_run().add_picture(str(path), width=Cm(width))
    paragraph(doc.add_paragraph(), caption, 10.5, align=Align.CENTER, leading=15, after=6)


def body(doc, lines):
    i = 0
    newpage = False
    while i < len(lines):
        t = lines[i].strip()
        i += 1
        if not t:
            continue
        if t == "---":
            newpage = True
        elif t.startswith("##"):
            hashes, text = t.split(" ", 1)
            level = len(hashes) - 1
            p = doc.add_paragraph(style=f"Heading {level}")
            paragraph(
                p,
                text,
                [22, 15, 12][level - 1],
                bold=True,
                leading=[31, 22, 18][level - 1],
                before=0 if newpage else 8,
                after=7,
                east="黑体",
            )
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.page_break_before = newpage
            newpage = False
        elif t.startswith("|"):
            rows = []
            while True:
                if not re.fullmatch(r"[ |:-]+", t):
                    rows.append([x.strip() for x in t.strip("|").split("|")])
                if i == len(lines) or not lines[i].startswith("|"):
                    break
                t = lines[i].strip()
                i += 1
            table(doc, rows)
        elif t.startswith("!["):
            caption, src = t[2:-1].split("](")
            figure(doc, src, caption)
        elif t.startswith(chr(96) * 3):
            start = i
            while not lines[i].startswith(chr(96) * 3):
                i += 1
            paragraph(
                doc.add_paragraph(),
                "\n".join(lines[start:i]),
                9.5,
                leading=14,
                before=3,
                after=6,
                latin="Consolas",
            )
            i += 1
        elif re.match(r"表 \d", t):
            p = paragraph(doc.add_paragraph(), t, 10.5, align=Align.CENTER, leading=16)
            p.paragraph_format.keep_with_next = True
        else:
            paragraph(doc.add_paragraph(), t, indent=24, align=Align.JUSTIFY, leading=18)
    assert not newpage


def resolve_template(ref_dir, num):
    """按文档类型定位样式模板，支持自定义模板目录或复用已有分册样式。"""
    patterns = (
        ("02-*.docx", "需求*.docx") if num == 2 else ("03-*.docx", "概要设计*.docx")
    )
    for pattern in patterns:
        match = next(ref_dir.glob(pattern), None)
        if match is not None:
            return match
    raise FileNotFoundError(f"未在 {ref_dir} 中找到可用的 Word 样式模板")


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    ref_dir = Path(args[0]) if args else OUT
    selected = set(args[1:]) if len(args) > 1 else None
    OUT.mkdir(exist_ok=True)
    for f in sorted(DOCS.glob("0*.md")):
        num = int(f.name[:2])
        if selected and str(num) not in selected:
            continue
        lines = f.read_text(encoding="utf8").splitlines()
        title = lines[0][2:]
        ref = resolve_template(ref_dir, num)
        doc = clean_template(ref)
        doc.core_properties.author = "MSHD"
        doc.core_properties.title = title
        doc.core_properties.comments = ""
        front(doc, title, num)
        body(doc, lines[1:])
        doc.save(OUT / (f.stem + ".docx"))
        print(f.stem, len(doc.tables))


if __name__ == "__main__":
    main()
