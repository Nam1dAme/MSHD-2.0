CREATE TABLE IF NOT EXISTS report_state(
    report_id TEXT PRIMARY KEY REFERENCES reports(id),
    status TEXT NOT NULL CHECK(status IN ('expired', 'archived'))
);

CREATE TABLE IF NOT EXISTS report_history(
    report_id TEXT NOT NULL REFERENCES reports(id),
    version INTEGER NOT NULL,
    changed_at INTEGER NOT NULL,
    reason TEXT NOT NULL,
    snapshot TEXT NOT NULL,
    PRIMARY KEY(report_id, version)
);

CREATE VIEW IF NOT EXISTS reports_with_status AS
    SELECT reports.*, COALESCE(report_state.status, 'active') AS status
    FROM reports LEFT JOIN report_state ON report_state.report_id = reports.id;
