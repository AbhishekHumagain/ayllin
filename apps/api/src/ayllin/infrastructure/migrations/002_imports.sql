CREATE TABLE IF NOT EXISTS integrations (
    provider TEXT PRIMARY KEY,
    state TEXT NOT NULL DEFAULT 'not_connected',
    last_success REAL,
    last_attempt REAL,
    next_sync REAL NOT NULL DEFAULT 0,
    lease_owner TEXT,
    lease_until REAL,
    item_count INTEGER NOT NULL DEFAULT 0,
    error TEXT
);
CREATE TABLE IF NOT EXISTS imported_items (
    provider TEXT NOT NULL,
    external_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    context TEXT NOT NULL,
    starts_at REAL,
    ends_at REAL,
    all_day INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    source_url TEXT,
    seen_at REAL NOT NULL,
    PRIMARY KEY(provider, external_id)
);
