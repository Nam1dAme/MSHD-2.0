"""从 AWS Terrain Tiles 生成 MSHD 离线地形晕渲。仅用于制图，详见 web/terrain/sources.txt。"""

import argparse
import hashlib
import io
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, label

ROOT = Path(__file__).resolve().parents[1]
TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium"
# z、左上角和右下角 XYZ 坐标，右下界不含。保持 web/js/map.js 中的配准不变。
EXTENTS = {
    "relief": (7, 88, 40, 114, 62),
    "detail": (9, 390, 200, 408, 213),
}
# 海拔分层设色仅指示起伏，颜色不表示植被、积雪、灾害等级或行政范围。
RAMP = [
    (-3000, (159, 201, 218)),
    (-1, (190, 221, 226)),
    (0, (237, 238, 224)),
    (120, (231, 235, 217)),
    (500, (214, 228, 204)),
    (1300, (190, 216, 191)),
    (2200, (184, 208, 187)),
    (3000, (199, 215, 193)),
    (3600, (213, 219, 198)),
    (4400, (228, 218, 199)),
    (4900, (234, 227, 216)),
    (5400, (244, 243, 239)),
    (6000, (251, 253, 253)),
]


def tile(cache, z, x, y):
    path = cache / f"{z}-{x}-{y}.png"
    if path.exists():
        return path.read_bytes()
    for retry in range(4):
        try:
            with urlopen(f"{TILES}/{z}/{x}/{y}.png", timeout=40) as response:
                raw = response.read()
            with Image.open(io.BytesIO(raw)) as im:
                im.verify()
            path.write_bytes(raw)
            return raw
        except OSError:
            if retry == 3:
                raise
            time.sleep(2**retry)


def load(cache, z, x0, y0, x1, y1):
    """拼接原始海拔，再求坡度，避免瓦片接缝。"""
    heights = np.empty(((y1 - y0) * 256, (x1 - x0) * 256), dtype=np.float32)
    digest = hashlib.sha256()
    coords = [(x, y) for y in range(y0, y1) for x in range(x0, x1)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for (x, y), raw in zip(coords, pool.map(lambda xy: tile(cache, z, *xy), coords)):
            digest.update(raw)
            with Image.open(io.BytesIO(raw)) as im:
                if im.size != (256, 256) or im.mode != "RGB":
                    raise ValueError(f"Unexpected tile {z}/{x}/{y}")
                r, g, b = np.asarray(im, dtype=np.float32).transpose(2, 0, 1)
            i, j = (y - y0) * 256, (x - x0) * 256
            heights[i : i + 256, j : j + 256] = (r * 256 + g + b / 256) - 32768
    print(f"{len(coords)} tiles Z{z} SHA-256 {digest.hexdigest()}")
    return heights


def shade(dem, meters, ocean):
    """西北方向光。保留细小山脊，同时用两级平滑地形表现大尺度山体。"""
    light = np.zeros_like(dem)
    for sigma, weight in ((0.55, 0.54), (2, 0.29), (6, 0.17)):
        surface = gaussian_filter(dem, sigma)
        dy, dx = np.gradient(surface)
        contrast = (4.0 + sigma * 1.9) / meters
        light += weight * np.tanh((dx * 0.58 + dy * 0.82) * contrast)
    # 提亮高处的脊线，背阴坡略偏冷色，避免遮没上层文字。
    delta = light * 54 + np.tanh((dem - surface) / (meters * 0.55)) * 13
    delta = np.where(ocean, delta * 0.14, delta)
    # 内陆低于海平面的洼地仍使用低地色。此处只调节设色，未修改高程。
    color_level = np.where(ocean, dem, np.maximum(dem, 0))
    stops, palette = zip(*RAMP)
    rgba = np.empty((*dem.shape, 4), dtype=np.uint8)
    for channel, colors in enumerate(zip(*palette)):
        tint = np.interp(color_level, stops, colors)
        shift = delta * (1.12, 1, 0.80)[channel]
        rgba[:, :, channel] = np.clip(tint + shift, 0, 255)
    return rgba


def render(dem, z, y0):
    height, width = dem.shape
    # 海洋近似取接触图幅边缘的负高程连通域，避免给吐鲁番等内陆盆地涂上海色。
    patches, _ = label(dem < 0)
    edge = np.concatenate((patches[0], patches[-1], patches[:, 0], patches[:, -1]))
    ocean = np.isin(patches, np.unique(edge[edge != 0]))
    del patches
    world = 256 * 2**z
    rows = (np.arange(height) + 0.5 + 256 * y0) / world
    meters = 40075016.6856 / world / np.cosh(np.pi * (1 - 2 * rows))
    meters = meters.astype(np.float32)[:, None]
    image = Image.new("RGBA", (width, height))
    xdist = np.minimum(np.arange(width), np.arange(width - 1, -1, -1))
    # 仅保留当前条带的中间量，邻域包含最大核半径加梯度余量。
    for y in range(0, height, 384):
        yend = min(y + 384, height)
        start, end = max(0, y - 26), min(yend + 26, height)
        rgba = shade(dem[start:end], meters[start:end], ocean[start:end])[y - start : yend - start]
        ydist = np.minimum(np.arange(y, yend), height - np.arange(y, yend) - 1)
        rgba[:, :, 3] = np.clip(np.minimum(ydist[:, None], xdist) * 2, 0, 255)
        image.paste(Image.fromarray(rgba), (0, y))
    return image


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path, help="原始 PNG 缓存目录，请放在仓库外")
    p.add_argument("--out", type=Path, default=ROOT / "web" / "terrain")
    args = p.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, extent in EXTENTS.items():
        dem = load(args.cache, *extent)
        z, _, y0, _, _ = extent
        image = render(dem, z, y0)
        path = args.out / f"{name}.webp"
        image.save(path, quality=83, method=5)
        print(
            path.name,
            image.size,
            path.stat().st_size,
            hashlib.sha256(path.read_bytes()).hexdigest(),
        )


if __name__ == "__main__":
    main()
