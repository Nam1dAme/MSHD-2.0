"""Derive distinct teacher-defined measures, never allocate synthetic locations."""

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone

from disaster_lifecycle_service.domain_aggregate.disaster_record import insert
from ingestion_service.codec import decode
from ingestion_service.parsers.media import media
from standard_geo_service.admin_division.region_directory import INTENSITY_TOWNS, find_region

PLACES = {"Southern Qinghai, China": "630000000000", "eastern Sichuan, China": "510000000000"}
MAIN = {"usp000g650": "513221000000", "us7000e54r": "632626000000"}
MEM = "d470f5caa59b32c02fd32fb2cded9e9819a3cf526c21cd79521424ddd4fa3a60"
TELECOM = "9d786e2be8041fd9dff3c69d586c7e8794d105aa576115280a24a3cdf69953c9"
HZ = "9aeec4092e593c87a041715e6fb84a852c532a3a21b9d43547f0c9eebe5fb768"
LAKE = "7f4a812dc459d9c4450819108d4338b10bcb93149526a1d01664b2b15f600dac"
IEF = "3885f947933d26251ae4b47356d44751a20098579ae9161d0190302e7de0ede7"
XH_MD = "c54f9b43027b682b9c3ef20d324e35c5e034864dd2322970172f575e8b45ca54"
AUDIO = "1a5bfb321d22ec4d6a0e268b0bb9f29d9d0fe5db5c074b4b13fa8f95b81e00c3"
VIDEO = "644158afe009865adff94e948a55fef349e97f241485954ef59f6f7a42d5db5c"
MAP = "8a55da11a1e857e4e96ed0b362fac905760ecdf5d6925a1a4879e78eea92049c"
LIQ_FIG = "394e793ae9784ed83ff50c8d61d1b2def0c4401176ab4185cc8b3780155820fc"
LIQ_PDF = "a82c78dbbd36a801c030a98acf8a3d52ed0a99111fad4faf37ad0891dc19f6f7"
USGS_LANDSLIDE = "1ee79fab2413582b02824a4334765cff735dd25402683d5e69b80aecc6c5b831"
USGS_RUBBLE = "0cdc1a305962ed13d041480016b51cccfbeb4c2e7ce706b6d3718661c667890b"


def catalog_region(row):
    """Map reviewed USGS events to verified mainshock county or interior provincial scope."""
    uid = row["id"]
    if uid in MAIN:
        return MAIN[uid]
    place = row.get("place", "")
    if "border" in place.lower():
        return None
    if place in PLACES:
        return PLACES[place]
    try:
        lat = float(row["latitude"])
        lon = float(row["longitude"])
    except (KeyError, TypeError, ValueError):
        return None
    # Conservative interior bounds well inside a single province; never infer county/town.
    if row.get("collection") == "wenchuan":
        if 30.5 <= lat <= 32.6 and 101.5 <= lon <= 105.2 and not (lat > 32.45 and lon > 104.2):
            return "510000000000"
    elif row.get("collection") == "maduo":
        if lat >= 34.0 and 97.5 <= lon <= 101.5:
            return "630000000000"
    return None


def catalog_measures(row):
    uid = row["id"]
    region = catalog_region(row)
    if not region or row["type"] != "earthquake" or row["status"] != "reviewed":
        return
    yield region, "101001", f"纬度 {row['latitude']}°，经度 {row['longitude']}°"
    if uid not in MAIN:  # The original workbook already contains these six records.
        yield region, "101002", row["time"] + " UTC"
        yield region, "101003", row["mag"] + " " + row["magType"]
        yield region, "101004", row["depth"] + " km"


def origin(row):
    value = datetime.fromisoformat(row["time"])
    if value.utcoffset() != timedelta(0):
        raise ValueError("USGS 震发时间须带 UTC 标识")
    return value.astimezone(timezone(timedelta(hours=8))).strftime("%Y%m%d%H%M%S")


def town_coverage(db, text):
    """Merge overlapping intensity bands at town scope, not village or whole-town intensity."""
    bands = re.findall(r"([ⅥⅦⅧⅨⅩ])度\(\d+度\)区面积[^。]*?主要涉及([^。]+)。", text)
    if len(bands) != 5:
        raise ValueError("烈度区原文发生变化")
    for region in sorted(INTENSITY_TOWNS):
        label = find_region(db, region)
        if not label:
            raise ValueError(region)
        county, town = label[1].split()[2:4]
        matched = []
        for level, areas in bands:
            for section in areas.split("，"):
                if county in section and town in section.split(county)[1].split("、"):
                    matched.append(level)
        if not matched:
            raise ValueError(label)
        yield region, f"{county}{town}涉及{'、'.join(matched)}度区（局部涉及，非全乡镇统一烈度）"


def expand(db, store):
    catalog = {uid: json.loads(meta) for uid, meta in store.execute(
        "SELECT uid,metadata FROM sources WHERE kind='地震目录'")}
    required_docs = (
        MEM, TELECOM, HZ, LAKE, IEF, XH_MD,
        AUDIO, VIDEO, MAP, LIQ_FIG, LIQ_PDF, USGS_LANDSLIDE, USGS_RUBBLE,
    )
    docs = {}
    for uid in required_docs:
        source = store.execute("SELECT url,payload FROM sources WHERE uid=?", (uid,)).fetchone()
        if not source or hashlib.sha256(source[1]).hexdigest() != uid:
            raise ValueError("缺少已核验原件 " + uid)
        docs[uid] = source
    batch, links = {}, []
    wc, md = "usp000g650", "us7000e54r"

    def add(event_id, region, metric, value, source, carrier="0", observation=False, ext=None):
        row = catalog[event_id]
        event = "汶川" if row["collection"] == "wenchuan" else "玛多"
        code = region + origin(row) + "300" + carrier + metric
        info = decode(code, db)
        if code in batch:
            raise ValueError("同码冲突 " + code)
        meta = {"event_id": event_id, "source_id": source, "value": value, "metric": metric}
        if observation:
            meta["observation_id"] = source[:8] + "-" + region + "-" + metric
        if source == event_id:
            url, digest = row["source_url"], row["source_sha256"]
            if event_id in MAIN:
                scope = row["place"] + "（主震县域）"
            elif row["place"] in PLACES:
                scope = row["place"] + "（仅省级范围）"
            else:
                scope = f"{info['location']}（由 USGS 复核震中经纬度落入省域确定，不推断县乡；原始地点：{row['place']}）"
            meta["place"] = row["place"]
        else:
            url, digest = docs[source][0], source
            scope = info["location"]
        desc = (f"{event}收集范围｜{info['subtype']} · {info['metric']}｜{value}\n"
                f"资料范围：{scope}。震发时间按北京时间整秒编码，原始 UTC {row['time']}。\n"
                f"关联地震：{event_id} · {row['source_url']}\n资料来源：{url}\n原件 SHA-256：{digest}")
        if carrier == "0":
            item = dict(id=code, desc=desc)
            # Only mainshocks get individual DOM map markers; all 801 catalog epicenters render on Canvas.
            if source == event_id and event_id in MAIN:
                item["geo"] = dict(lon=float(row["longitude"]), lat=float(row["latitude"]), radii=[])
        else:
            suffix = ext or {"1": ".png", "2": ".mp3", "3": ".mp4", "4": ".pdf"}[carrier]
            item = media(code + suffix, docs[source][1], desc)
        batch[code] = item
        links.append((code, source, event, json.dumps(meta, ensure_ascii=False)))

    for row in catalog.values():
        for region, metric, value in catalog_measures(row):
            add(row["id"], region, metric, value, row["id"])

    def body(uid):
        return re.sub(r"\s+", "", re.sub("<[^>]*>", "", docs[uid][1].decode("utf-8")))

    mem_text = body(MEM)
    telecom_text = body(TELECOM)
    hz_text = body(HZ)
    xh_md_text = body(XH_MD)

    for region, value in town_coverage(db, mem_text):
        add(md, region, "101005", value + "。应急管理部 2021-05-28", MEM)

    # Verified multimedia records covering all 4 non-text carriers (1=图像, 2=音频, 3=视频, 4=其他/PDF).
    add(md, MAIN[md], "101005", "玛多地震最高烈度Ⅹ度；烈度图覆盖多县，按主震归档。应急管理部 2021-05-28", MAP, "1", ext=".png")
    add(wc, MAIN[wc], "101003", "USGS 采访使用初报 7.8，发布页注明后修订为 7.9；按主震归档", AUDIO, "2", ext=".mp3")
    add(wc, "510000000000", "101005", "USGS 汶川地震现场视频（Yingying Huang 拍摄，Public Domain，按省级归档）", VIDEO, "3", ext=".mp4")
    add(md, MAIN[md], "507002", "Wang 等（2023）玛多地震土壤液化遥感研究图 4（CC BY 4.0，按主震县域归档）", LIQ_FIG, "1", ext=".png")
    add(md, MAIN[md], "507002", "Wang 等（2023）玛多地震土壤液化遥感研究论文 PDF（CC BY 4.0，按主震县域归档）", LIQ_PDF, "4", ext=".pdf")
    add(wc, "510000000000", "502003", "USGS 汶川地震红岩附近滑坡现场照片（Public Domain，按省级归档）", USGS_LANDSLIDE, "1", ext=".jpg")
    add(wc, "510000000000", "305003", "USGS 汶川地震震后建筑废墟现场照片（Public Domain，按省级归档）", USGS_RUBBLE, "1", ext=".jpg")

    # Verified MIIT Sichuan telecom totals & county disruptions (2008-05-19 08时).
    if "616" not in telecom_text or "16507" not in telecom_text or "10960" not in telecom_text:
        raise ValueError("工信部通信灾损原文核验失败")
    add(wc, "510000000000", "406001",
        "四川地震灾区有线交换局受损616个、无线基站累计受损16507个。工信部发布会，统计截至 2008-05-19 08时",
        TELECOM, observation=True)
    add(wc, "510000000000", "406002",
        "四川地震灾区传输光缆损毁10960皮长公里。工信部发布会，统计截至 2008-05-19 08时",
        TELECOM, observation=True)
    for county, name, damage in (
        ("513221", "汶川", "全部中断"), ("513222", "理县", "全部中断"), ("510726", "北川", "全部中断"),
        ("623023", "舟曲", "受阻"), ("623024", "迭部", "受阻"), ("621222", "文县", "受阻"),
        ("621224", "康县", "受阻"), ("621221", "成县", "受阻"),
    ):
        region = county + "000000"
        if name not in find_region(db, region)[1] or name not in telecom_text:
            raise ValueError(name)
        add(wc, region, "406003", f"{name}通信{damage}。工信部发布会，统计截至 2008-05-19 08时",
            TELECOM, observation=True)

    # Verified Hanzhong lifeline facilities, road damage length, and housing damage counts (coded as 305003, never converted to area).
    for metric, fact in (("405001", "27座变电站受损"), ("402001", "448处城乡供水设施受损或出现严重隐患"),
                         ("407001", "92座水库受损")):
        if fact not in hz_text:
            raise ValueError(fact)
        add(wc, "610700000000", metric, fact + "。汉中全市，统计截止未注明，2016-01-04 发布",
            HZ, observation=True)
    if "42112" not in hz_text or "144186" not in hz_text or "1945" not in hz_text:
        raise ValueError("汉中灾损原文核验失败")
    add(wc, "610700000000", "305003",
        "汉中全市房屋倒塌42112间、严重损坏144186间（原文按间统计，未提供结构分类与面积）。2016-01-04 发布",
        HZ, observation=True)
    add(wc, "610700000000", "401002",
        "汉中全市国省干线和地方公路损坏总里程1945公里。2016-01-04 发布",
        HZ, observation=True)
    for county, name, count in (("610726", "宁强", "14968"), ("610727", "略阳", "4654")):
        region = county + "000000"
        if name not in find_region(db, region)[1] or count not in hz_text:
            raise ValueError(name)
        add(wc, region, "305003",
            f"{name}县倒塌民房{count}间（原文按间统计，未提供结构分类与面积）。2016-01-04 发布",
            HZ, observation=True)

    # Verified Maduo township housing damage counts from Xinhua / Maduo County Publicity Dept (coded as 305003).
    for region, town, desc_val, token in (
        ("632626200000", "黄河乡", "黄河乡房屋受损625间（原文按间统计，未提供结构分类与面积）", "625"),
        ("632626201000", "扎陵湖乡", "扎陵湖乡房屋倒塌2处（原文按处统计，未提供结构分类与面积）", "扎陵湖乡"),
        ("632626101000", "花石峡镇", "花石峡镇房屋倒塌16处（原文按处统计，未提供结构分类与面积）", "花石峡镇"),
    ):
        if town not in find_region(db, region)[1] or token not in xh_md_text:
            raise ValueError(town)
        add(md, region, "305003",
            desc_val + "。新华社引述玛多县委宣传部，网页发布 2021-05-22 22:07",
            XH_MD, observation=True)

    for metric, value in (
        ("502003", "唐家山右岸岩质斜坡顺层滑动入江成坝，滑坡壁高约634 m"),
        ("507002", "唐家山堰塞坝平面面积约30万 m²，非湖面面积"),
        ("101005", "唐家山堰塞坝地区烈度在10度以上，仅该地点"),
    ):
        add(wc, "510726000000", metric, value + "。西藏自治区水利厅转载，2016-12-02",
            LAKE, observation=metric != "101005")
    for metric, value in (
        ("305003", "血麻村铁皮房受损较轻，仅指铁皮房"),
        ("505002", "血麻村庄及附近公路可见同震裂缝"),
        ("501003", "血麻村附近公路不稳定土质边坡崩塌"),
        ("401003", "血麻村附近公路破坏"),
        ("507002", "血麻村昌麻河河谷出现密集砂土液化点"),
    ):
        add(md, "632621100204", metric, value + "。震后调查，按血麻村及附近地段归档，地震预测研究所 2022-05-17",
            IEF, observation=True)

    incoming = []
    for code, item in batch.items():
        old = db.execute("SELECT desc,payload FROM reports WHERE id=?", (code,)).fetchone()
        if old is None:
            incoming.append(item)
        elif tuple(old) != (item["desc"], item.get("payload")):
            raise ValueError("编码冲突，保留原数据 " + code)
    store.executemany("INSERT OR IGNORE INTO links VALUES(?,?,?,?)", links)
    if incoming:
        insert(db, incoming)
    print("扩展指标核验", len(batch), "新增", len(incoming))
