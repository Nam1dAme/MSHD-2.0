"""SQLite online snapshot and non-overwriting restore."""

from pathlib import Path
from datetime import datetime
import sqlite3, argparse

ROOT = Path(__file__).resolve().parents[1]


# 将源库的一致副本保存到新文件，备份和还原共用此函数。
def snapshot(src, dest):
    if not src.is_file():
        raise FileNotFoundError(src)
    dest.parent.mkdir(exist_ok=True, parents=True)
    # 目标旁若还有日志文件，也应停止操作，避免混用不同时间的库文件。
    if any(Path(str(dest) + suffix).exists() for suffix in ("", "-wal", "-shm")):
        raise FileExistsError(f"目标已存在，拒绝覆盖 {dest}")
    source = sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True)
    target = sqlite3.connect(dest)
    try:
        # 使用 SQLite 备份接口，以便读取服务运行中已提交的数据。
        source.backup(target)
        if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("快照损坏")
        print(
            dest,
            target.execute("SELECT count(*) FROM reports").fetchone()[0],
            "records, integrity ok",
        )
    finally:
        source.close()
        target.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--restore", type=Path)
    args = parser.parse_args()
    live = ROOT / "data" / ("demo.db" if args.demo else "reports.db")
    if args.restore:
        snapshot(args.restore, live)
    else:
        snapshot(
            live,
            ROOT / "backups" / (live.stem + datetime.now().strftime("-%Y%m%d-%H%M%S.db")),
        )
