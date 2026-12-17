-- 编码是整条报送的主键。地名按入库时的区划信息保存。
CREATE TABLE IF NOT EXISTS reports(
    id TEXT PRIMARY KEY CHECK(length(id)=36),
    region TEXT NOT NULL,
    province TEXT NOT NULL,
    location TEXT NOT NULL,
    occurred TEXT NOT NULL,
    source TEXT NOT NULL,
    source_group TEXT NOT NULL,
    origin TEXT NOT NULL,
    carrier TEXT NOT NULL,
    form TEXT NOT NULL,
    category TEXT NOT NULL,
    kind TEXT NOT NULL,
    subtype TEXT NOT NULL,
    metric TEXT NOT NULL,
    desc TEXT NOT NULL,
    received INTEGER NOT NULL,
    ext TEXT,
    mime TEXT,
    payload BLOB,
    CHECK((carrier='0' AND payload IS NULL) OR (carrier!='0' AND payload IS NOT NULL))
);

-- 分别支持按发生时间排序、按类别筛选和按入库时间清理。
CREATE INDEX IF NOT EXISTS by_time ON reports(occurred DESC,id);
CREATE INDEX IF NOT EXISTS by_category ON reports(category,occurred);
CREATE INDEX IF NOT EXISTS by_receipt ON reports(received);

-- 允许原记录删除后继续查日志，批量操作的目标编码可为空。
CREATE TABLE IF NOT EXISTS audit(
    seq INTEGER PRIMARY KEY,
    action TEXT NOT NULL,
    target TEXT,
    amount INTEGER NOT NULL,
    stamp INTEGER NOT NULL
);

-- 空间信息按报送保存。升级旧库只增表，不改历史记录和区划库。
CREATE TABLE IF NOT EXISTS report_geo(
    report_id TEXT PRIMARY KEY REFERENCES reports(id) ON DELETE CASCADE,
    lon REAL NOT NULL CHECK(lon BETWEEN -180 AND 180),
    lat REAL NOT NULL CHECK(lat BETWEEN -85 AND 85),
    radii TEXT NOT NULL,
    simulated INTEGER NOT NULL DEFAULT 0 CHECK(simulated IN (0,1))
);
