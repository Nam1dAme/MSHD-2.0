-- 接入批次与结构化导入错误报告。
CREATE TABLE IF NOT EXISTS import_batch(
    batch_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    filename TEXT,
    mode TEXT NOT NULL,
    strategy TEXT NOT NULL,
    status TEXT NOT NULL,
    total INTEGER NOT NULL DEFAULT 0,
    succeeded INTEGER NOT NULL DEFAULT 0,
    failed INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS import_error(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id TEXT NOT NULL REFERENCES import_batch(batch_id) ON DELETE CASCADE,
    line INTEGER,
    target TEXT,
    error_code TEXT NOT NULL,
    field TEXT,
    message TEXT NOT NULL,
    suggestion TEXT NOT NULL,
    raw_value TEXT
);

CREATE INDEX IF NOT EXISTS by_import_batch ON import_error(batch_id);
CREATE INDEX IF NOT EXISTS by_import_created ON import_batch(created_at DESC);
