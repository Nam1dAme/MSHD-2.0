"""Generate deterministic local image, audio, video and spreadsheet samples."""

from pathlib import Path
from PIL import Image, ImageDraw
import sys
import subprocess
import shutil

root = Path(__file__).resolve().parents[1]
if str(root) not in sys.path:
    sys.path.insert(0, str(root))
vendor = root / "lib/vendor"
if vendor.is_dir():
    sys.path.append(str(vendor))
import openpyxl
from mshd.seed import SAMPLE, SAMPLES


def ff(*args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


def main():
    # 绘制模拟图样，测试上传与预览时不依赖外部图片。
    im = Image.new("RGB", (800, 450), "#103648")
    p = ImageDraw.Draw(im)
    for i in range(0, 800, 25):
        p.line((i, 0, i, 450), fill="#164254")
        p.line((0, i, 800, i), fill="#164254")
    for r in [45, 90, 135, 180]:
        p.ellipse((400 - r, 225 - r, 400 + r, 225 + r), outline="#20b5ad", width=2)
    p.line(
        [
            0,
            225,
            310,
            225,
            335,
            200,
            355,
            260,
            386,
            80,
            404,
            370,
            430,
            172,
            450,
            240,
            465,
            225,
            800,
            225,
        ],
        width=6,
        fill="white",
    )
    p.text((32, 24), "MSHD   /   SIMULATION", font_size=24)
    prefix = SAMPLE[:26]
    image = SAMPLES / (prefix + "1011302001.png")
    im.save(image)

    ff(
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:duration=2",
        "-filter:a",
        "volume=0.2",
        SAMPLES / (prefix + "1802202001.mp3"),
    )
    ff(
        "-loop",
        "1",
        "-i",
        image,
        "-t",
        "3",
        "-vf",
        "fade=in:d=1,format=yuv420p",
        "-c:v",
        "libx264",
        SAMPLES / (prefix + "2003401002.mp4"),
    )
    for f in list(SAMPLES.glob(prefix + "*")):
        shutil.copyfile(f, SAMPLES / ("11010100100120240502153000" + f.name[26:]))
    # 编码单元格写入字符串，防止 36 位数字在电子表格中丢失精度。
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.append(["id", "desc"])
    sheet.column_dimensions["A"].width = 48
    sheet.column_dimensions["B"].width = 25
    for suffix, desc in [
        ("1010302001", "80 平方米"),
        ("2000504002", "村道附近"),
        ("1800202001", "2 人"),
    ]:
        sheet.append(["11010100100120240502153000" + suffix, desc])
    book.save(SAMPLES / "import.xlsx")
    (SAMPLES / "qinghai.csv").write_text(
        "id,desc\n" + SAMPLE + ",500 平方米\n", encoding="utf-8-sig"
    )


if __name__ == "__main__":
    main()
