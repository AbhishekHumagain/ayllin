CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK(kind = 'demo_summary'),
    state TEXT NOT NULL CHECK(state IN ('queued','running','succeeded','failed','cancelled','awaiting_approval')),
    scheduled_at REAL NOT NULL,
    started_at REAL,
    finished_at REAL,
    lease_until REAL,
    attempts INTEGER NOT NULL DEFAULT 0,
    result TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS schedules (
    id TEXT PRIMARY KEY,
    interval_seconds INTEGER NOT NULL,
    next_run REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS worker_health (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    heartbeat REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    event TEXT NOT NULL,
    created_at REAL NOT NULL
);
