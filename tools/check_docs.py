"""核对分册正文、目录、表格、插图和合订报告中的实际页码。"""

import os
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pymupdf as pdf


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def norm(text):
    return re.sub(r"\s+", "", text)


def check():
    sources = sorted(DOCS.glob("0*.md"))
    assert len(sources) == 7
    whole = pdf.open(DOCS / "实验报告.pdf")
    starts = [link["page"] for link in whole[0].get_links()]
    assert len(starts) == 7
    web = (DOCS / "实验报告.html").read_text(encoding="utf8")
    assert web.count("<section id=") == 7
    for i, source in enumerate(sources):
        name = source.stem
        md = source.read_text(encoding="utf8")
        with zipfile.ZipFile(DOCS / "word" / (name + ".docx")) as z:
            assert z.testzip() is None
            data = z.read("word/document.xml").decode("utf8")
            root = ET.fromstring(data)
            content = norm("".join(t.text or "" for t in root.iter(W + "t")))
            assert "TOC " in data and "$" + "{" not in content
            forbidden = ["张三", "李四", "Vm.n", "XXXXX"]
            extra = os.getenv("MSHD_FORBIDDEN_WORDS", "")
            if extra:
                forbidden.extend(w.strip() for w in extra.split(",") if w.strip())
            assert not any(s in content for s in forbidden)
            count = len(list(root.iter(W + "tbl")))
            assert count == len(re.findall(r"^\|---", md, re.M)) + (i == 1)
            assert data.count("<w:drawing>") == md.count("![")
            # 逐行检查正文，防止漏掉段落、表格单元格或命令。
            for line in md.splitlines():
                if line.startswith(("![", "---", "|---", chr(96) * 3)):
                    continue
                expected = norm(line.lstrip("# ").replace("**", ""))
                if line.startswith("|"):
                    expected = expected.replace("|", "")
                assert expected in content, (source.name, line)
        start = starts[i]
        end = starts[i + 1] if i < 6 else len(whole)
        assert "MSHD" in whole[start].get_text()
        links = whole[start + 1].get_links()
        assert links and all(start + 2 <= k["page"] < end for k in links)
        for j in range(start + 2, end):
            text = norm(whole[j].get_text())
            assert len(text) > 100 and f"第{j - start - 1}页" in text, (name, j)
        print(name, end - start, "pages,", count, "tables,", len(links), "TOC links")
    print("PASS", len(whole), "pages", len(whole.get_toc()), "bookmarks")


if __name__ == "__main__":
    check()
