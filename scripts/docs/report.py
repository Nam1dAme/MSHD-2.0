"""合并 Word 导出件并建立可点击的目录，同时生成独立 HTML。"""

import base64
import html
import os
import re
from pathlib import Path

import mistune
import pymupdf as pdf


ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
PARTS = sorted(DOCS.glob("0*.md"))
assert len(PARTS) == 7
TITLE = "多源异构灾情数据的一体化编码管理"


def embed(match):
    """用文件内容替换相对地址，复制 HTML 时不用另带图片目录。"""
    path = DOCS / html.unescape(match.group(1))
    mime = "image/svg+xml" if path.suffix == ".svg" else "image/png"
    data = base64.b64encode(path.read_bytes()).decode()
    return f'src="data:{mime};base64,{data}"'


def build_html():
    render = mistune.create_markdown(plugins=["table"])
    menu, pages = [], []
    for i, part in enumerate(PARTS, 1):
        title, body = part.read_text(encoding="utf8").split("\n", 1)
        name = title[2:]
        menu.append(f'<li><a href="#p{i}">{name}</a></li>')
        content = re.sub('src="([^"]+)"', embed, render(body))
        pages.append(
            f'<section id="p{i}"><a href="#top">返回目录</a>'
            f"<h1>第 {i} 册　{name}</h1>{content}</section>"
        )
    css = """
    body{max-width:850px;padding:3vw;margin:auto;font:17px/1.85 SimSun,serif;color:#181818}
    h1,h2,h3,h4{font-family:SimHei,sans-serif;line-height:1.4;margin-top:1.5em}
    header{text-align:center}h1{font-size:1.8em}h2{font-size:1.45em}
    section{border-top:2px solid;margin:3em 0;padding-top:1em}
    section>a{float:right}p{text-indent:2em}a{color:#145772}
    table{border-collapse:collapse;width:100%;font-size:.93em;line-height:1.6}
    td,th{border:1px solid #555;padding:6px 10px;overflow-wrap:anywhere}
    img{display:block;max-width:100%;margin:auto}
    p:has(img){text-indent:0}hr{border:0;border-top:1px solid #ccc;margin:2em auto}
    pre{background:#f4f6f6;padding:1em;white-space:pre-wrap;overflow-wrap:anywhere}
    code{font:15px/1.6 Consolas,monospace}
    @media(max-width:630px){body{font-size:15px}table{display:block;overflow:auto}td{min-width:65px}}
    """
    content = (
        f'<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>MSHD 软件工程实践报告</title><style>{css}</style><body id="top">'
        f"<header><h1>{TITLE}</h1>MSHD 2.0　软件工程实践报告　2026 年 12 月 15 日</header>"
        f"<nav><h2>分册目录</h2><ol>{''.join(menu)}</ol></nav>{''.join(pages)}</body></html>"
    )
    (DOCS / "实验报告.html").write_text(content, encoding="utf8")


def find_cjk_font():
    """按环境变量与常见系统路径查找中文字体，避免跨平台硬编码崩溃。"""
    candidates = [
        os.getenv("MSHD_FONT_PATH", ""),
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/msyh.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    ]
    for item in candidates:
        if item and Path(item).is_file():
            return item
    return None


def build_pdf():
    result = pdf.open()
    result.new_page(width=595.28, height=841.89)
    index, entries = [], []
    for i, part in enumerate(PARTS, 1):
        name = part.read_text(encoding="utf8").splitlines()[0][2:]
        path = ROOT / "tmp/word" / (part.stem + ".pdf")
        with pdf.open(path) as doc:
            start = len(result)
            index.append([1, f"第 {i} 册  {name}", start + 1])
            entries.append((name, start))
            for page in list(doc)[2:]:
                lines = [t.strip() for t in page.get_text().splitlines() if t.strip()]
                assert len(lines) >= 3 and "MSHD" in lines[0], (path, page.number)
                index.append([2, lines[2], start + page.number + 1])
            result.insert_pdf(doc)
    cover = result[0]
    fontfile = find_cjk_font()
    if fontfile:
        cover.insert_font(fontname="hei", fontfile=fontfile)
        fontname = "hei"
    else:
        fontname = "china-s"

    def put(x, y, value, size):
        cover.insert_text((x, y), value, fontname=fontname, fontsize=size)

    put(80, 100, "MSHD 2.0", 21)
    put(80, 154, TITLE, 24)
    put(80, 196, "软件工程实践报告", 20)
    put(80, 244, "2026 年 12 月 15 日", 12)
    put(80, 335, "分册目录", 17)
    put(467, 335, "起始页", 12)
    for i, (name, start) in enumerate(entries):
        y = 390 + i * 44
        put(80, y, f"{i + 1:02}    {name}", 14)
        put(480, y, str(start + 1), 14)
        cover.draw_line((80, y + 11), (508, y + 11), width=0.35, color=(0.65,) * 3)
        cover.insert_link(
            {
                "kind": pdf.LINK_GOTO,
                "from": pdf.Rect(79, y - 18, 510, y + 10),
                "page": start,
            }
        )
    put(80, 746, "本页按合订顺序计页。各册目录从该册正文第一页起算。", 11)
    result.set_toc(index)
    result.set_metadata({"title": TITLE + "  软件工程实践报告", "author": "MSHD"})
    result.subset_fonts()
    result.save(DOCS / "实验报告.pdf", garbage=4, deflate=True)
    with pdf.open(DOCS / "实验报告.pdf") as final:
        assert len(final[0].get_links()) == 7
        print("PDF", len(final), "pages", len(index), "bookmarks")
        final[0].get_pixmap().save(ROOT / "tmp/cover.png")


if __name__ == "__main__":
    build_html()
    build_pdf()
