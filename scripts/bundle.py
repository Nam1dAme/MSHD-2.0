"""将程序、文档和实测记录一起交付。"""

import hashlib
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
RELEASE = DIST / "MSHD-2.0.zip"
ARCHIVE = DIST / "MSHD-2.0-Lab.zip"


def collect():
    # 逐项核对部署包，避免发出旧版应用和新版文档。
    checksum = DIST / "SHA256.txt"
    expected = checksum.read_text(encoding="ascii").split()[0]
    if hashlib.sha256(RELEASE.read_bytes()).hexdigest() != expected:
        raise ValueError("部署包的校验值不匹配")
    files = {RELEASE, checksum}
    with zipfile.ZipFile(RELEASE) as package:
        for name in package.namelist():
            path = ROOT / name
            if path.read_bytes() != package.read(name):
                raise ValueError(f"请先重新生成部署包，文件已变化 {name}")
            files.add(path)
    for folder in ("docs", "scripts", "tests", "evidence"):
        files.update(
            path
            for path in (ROOT / folder).rglob("*")
            if path.is_file()
            and "__pycache__" not in path.parts
            and not path.name.startswith("~$")
        )

    return files


def main():
    files = collect()
    with zipfile.ZipFile(ARCHIVE, "w", zipfile.ZIP_DEFLATED) as out:
        for path in sorted(files):
            out.write(path, path.relative_to(ROOT).as_posix())
        out.writestr("tmp/", "")
    with zipfile.ZipFile(ARCHIVE) as package:
        if package.testzip() is not None:
            raise ValueError("压缩包内容损坏")
        names = package.namelist()
        assert len([s for s in names if s.endswith(".docx")]) == 7
        assert [s for s in names if s.endswith(".db")] == ["data/regions.db"]
        assert "docs/实验报告.pdf" in names and "mshd/__init__.py" in names
    digest = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
    (DIST / "Lab-SHA256.txt").write_text(f"{digest}  {ARCHIVE.name}\n", encoding="ascii")
    print(len(files), "files verified", digest)


if __name__ == "__main__":
    main()
