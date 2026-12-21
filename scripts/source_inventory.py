"""Verify source inventories before importing the local archive."""
import csv
import hashlib
import io
import logging
import re
from urllib.parse import urlsplit

from mshd_shared.config import ROOT

INDEX_HASH = "97f3987b26865ceb56a517e63460482393a8436821107132dfa312ff5f99d029"
EXTRAS = (
    ("tmp/m0-source-review/remotesensing-15-01032.pdf", "论文", "玛多",
     "Wang 等（2023）· 玛多地震土壤液化研究",
     "https://doi.org/10.3390/rs15041032",
     "a82c78dbbd36a801c030a98acf8a3d52ed0a99111fad4faf37ad0891dc19f6f7"),
    ("20080512_44_ChinaQuake.mp3", "音频", "汶川", "USGS 地震采访",
     "https://www.usgs.gov/media/audio/magnitude-79-earthquake-china",
     "1a5bfb321d22ec4d6a0e268b0bb9f29d9d0fe5db5c074b4b13fa8f95b81e00c3"),
    ("china_earthquake_huang.mp4", "视频", "汶川", "Yingying Huang · 汶川地震现场",
     "https://www.usgs.gov/media/videos/wenchuan-sichuan-china-earthquake-filmed-yingying-huang",
     "644158afe009865adff94e948a55fef349e97f241485954ef59f6f7a42d5db5c"),
    ("tmp/m0-source-review/maduo-wang-figure4-crop-240dpi.png", "图件", "玛多",
     "Wang 等（2023）· 玛多土壤液化研究图 4 裁切 · CC BY 4.0",
     "https://doi.org/10.3390/rs15041032",
     "394e793ae9784ed83ff50c8d61d1b2def0c4401176ab4185cc8b3780155820fc"),
)
# Saved copies differ from the publisher's live HTML. Only expose the index.
PAGE_EVENTS = {
    "68179a54151d96e010f327134c409124fb0ab14f18334e62bccca1c037da557f": "汶川",
    "447e84f828ae8c78f89db8d182bd8165f25ffd7600bfa6799944ed1e332656c2": "汶川",
    "7b549df4b0aefad3d0b0673e354ea3ef0ad1ce94ef4a7caab91e4725dcef9dec": "汶川",  # 2008年政府工作报
    "3885f947933d26251ae4b47356d44751a20098579ae9161d0190302e7de0ede7": "玛多",  # 2021年5月22日
    "3418afaba1e54aa5ec289865ad85370c792c09c0ec22d6d03cf3ff9fb965403c": "玛多",  # [新闻直播间]青海玛
    "9aeec4092e593c87a041715e6fb84a852c532a3a21b9d43547f0c9eebe5fb768": "汶川",  # “5·12”地震与汉
    "c6bcbb18322bdb7c6dfe53484c3eed48037edb3eccad1dfc74cf2c0fd244259c": "汶川",  # 【关于印发汶川地震灾
    "32d813eb4ff58b4c54cc84bd3046bd87bd1812156e788bd442c6e8edbd20f6a5": "玛多",  # 向震中挺进！——武警
    "7f4a812dc459d9c4450819108d4338b10bcb93149526a1d01664b2b15f600dac": "汶川",  # 堰塞湖成因与工程地质
    "9d786e2be8041fd9dff3c69d586c7e8794d105aa576115280a24a3cdf69953c9": "汶川",  # 奚国华在新闻发布会上
    "1e2f7613e0483737bad74a7bdfef14cbbf639f8a0fce831bc42cec9d03239402": "玛多",  # 应急管理部工作组抵达
    "dc30a7e7ec68138e2142236e80732f70594dfda28e4dc995ca0bead37fbabfa9": "玛多",  # 青海玛多地震抗震救灾
    "c54f9b43027b682b9c3ef20d324e35c5e034864dd2322970172f575e8b45ca54": "玛多",  # 青海玛多地震造成13
    "55d7c4f5b3fbdc9bf771c0285882930d01dd5be647352081c86b4d42b7f5766c": "玛多",  # 青海省交通运输厅-【
    "1b83baad5f1b4c687a2e8f05a4e79cb0e4f5ec534368090fa46d674aa36bf2a7": "玛多",  # 青海省交通运输厅-省
    "4eb6df906551d078c9f29f6de7de276861ac0f7f6c793dc12c895a8edd754aee": "玛多",  # 黄河源头：风雪中那温
    "6ef507e0f58afa29eba15b9b7ded583ed97144796063d2772d1c1f0ffa42d20e": "汶川",  # 国务院批转国务院抗震
    "73ab410adcb0d63537d51a6384da8034766bf5ff46ca4e4c78ac641587e326c9": "玛多",  # 应急管理部发布202
    "d470f5caa59b32c02fd32fb2cded9e9819a3cf526c21cd79521424ddd4fa3a60": "玛多",  # 应急管理部发布青海玛
    "0c1d44b9e6d5005a910e836c9535c8c816ed0f857f28036af53add07a53aaaa6": "玛多",  # 应急管理部持续部署指
    "3f5573682c6882915ef61e86c8a461172bfc9f3927a4fd50353bc9354b0848ad": "汶川",  # 民政部 发展改革委 
    "ae5207ad029c8f843729d3c4d3bb2dabfc4641802e5a310375e17870e16844c0": "玛多",  # 高分卫星助力青海抗震
}


def checked_bytes(path, digest):
    try:
        data = path.read_bytes()
    except OSError:
        return None
    return data if hashlib.sha256(data).hexdigest() == digest else None


def local_index(audit, root=ROOT):
    review = root / "tmp/m0-source-review"
    files = {}
    rows = []
    for name, kind, event, title, url, digest in EXTRAS:
        path = root / name
        if checked_bytes(path, digest):
            files[digest] = path
            rows.append(dict(event=event, kind=kind, title=title, url=url, digest=digest,
                             rights={"论文": "CC BY 4.0", "图件": "CC BY 4.0 · 已裁切"}.get(kind, "来源页标示 Public Domain")))
    inventory = checked_bytes(review / "image-inventory.csv", INDEX_HASH)
    if inventory:
        for entry in csv.DictReader(io.StringIO(inventory.decode("utf-8-sig"))):
            digest = entry["sha256"]
            path = root / entry["file"].replace("\\", "/")
            if digest in files or not checked_bytes(path, digest):
                continue
            files[digest] = path
            kind = "缩略图" if int(entry["width"]) <= 160 else "图片"
            rows.append(dict(event=entry["event"], kind=kind, title=path.name,
                             size=f"{entry['width']} × {entry['height']}", url=entry["source_page"],
                             digest=digest, rights="逐图许可待核 · 仅本机核对"))
    else:
        logging.warning("本机图片清单不存在或摘要不同，跳过网页图片")
    seen = set()
    for folder in (review, root):
        for path in sorted(folder.glob("*.html")):
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            event = PAGE_EVENTS.get(digest)
            if not event:
                continue
            saved = re.search(rb"saved from url=\(\d+\)(https://[^ ]+) -->", raw[:600])
            if not saved:
                continue
            url = saved[1].decode("ascii", "ignore")
            if url in seen or not urlsplit(url).hostname:
                continue
            seen.add(url)
            files[digest] = path
            rows.append(dict(event=event, kind="网页", title=path.stem, url=url,
                             digest=digest, rights="本机网页快照 · 逐项许可待核"))
    with audit.open(encoding="utf-8-sig", newline="") as stream:
        observations = list(csv.DictReader(stream))
    for row in observations:
        row.pop("source_file", None)
    return rows, files, observations
