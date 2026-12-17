"""Build an offline release without mutable data or local secrets."""

from pathlib import Path
import zipfile
import hashlib


def main():
    root = Path(__file__).resolve().parents[1]
    vendor = root / "lib/vendor"
    if not vendor.is_dir():
        raise SystemExit(
            "缺少离线依赖目录 lib/vendor。请先执行: pip install -r requirements.txt -t lib/vendor"
        )
    out = root / "dist"
    out.mkdir(exist_ok=True)
    # 只收集发布所需文件。演示库、正式报送和快照不能打包。
    files = [
        root / f
        for f in [
            "app.py",
            "store.py",
            "ingest.py",
            "codec.py",
            "seed.py",
            "schema.sql",
            "start.cmd",
            "demo.cmd",
            "start.sh",
            "demo.sh",
            "requirements.txt",
            "README.md",
            "data/regions.db",
            "scripts/backup.py",
            "scripts/regions.py",
            "tests/reference.py",
            "tests/test_system.py",
            "tests/perf.py",
        ]
    ]
    for folder in ["static", "lib/vendor", "samples"]:
        files.extend(
            f
            for f in (root / folder).rglob("*")
            if f.is_file()
            and "__pycache__" not in f.parts
            and not f.is_relative_to(root / "lib/vendor/bin")
        )
    target = out / "MSHD-2.0.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(files):
            z.write(f, f.relative_to(root).as_posix())
    # 按最终的压缩包字节计算校验值，解压前可独立核对。
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (out / "SHA256.txt").write_text(f"{digest}  {target.name}\n", encoding="ascii")
    print(len(files), target.stat().st_size, digest)


if __name__ == "__main__":
    main()
