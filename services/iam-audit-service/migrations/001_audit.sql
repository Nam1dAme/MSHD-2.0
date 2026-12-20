-- 全局审计日志（只追加；原记录删除后仍保留日志，批量操作目标编码可为空）。
CREATE TABLE IF NOT EXISTS audit(
    seq INTEGER PRIMARY KEY,
    action TEXT NOT NULL,
    target TEXT,
    amount INTEGER NOT NULL,
    stamp INTEGER NOT NULL
);
