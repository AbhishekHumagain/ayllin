CREATE TABLE IF NOT EXISTS seen_vacancy_emails (
    external_id TEXT PRIMARY KEY,
    first_seen REAL NOT NULL
);
INSERT OR IGNORE INTO seen_vacancy_emails SELECT external_id,seen_at FROM imported_items WHERE provider='gmail' AND kind='email';
CREATE TABLE IF NOT EXISTS vacancy_email_history (
    external_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    sender TEXT NOT NULL,
    received_at REAL,
    source_url TEXT,
    first_seen REAL NOT NULL
);
INSERT OR IGNORE INTO vacancy_email_history SELECT external_id,title,context,starts_at,source_url,seen_at FROM imported_items WHERE provider='gmail' AND kind='email';
CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    created_at REAL NOT NULL,
    new_count INTEGER NOT NULL,
    discord_state TEXT NOT NULL,
    last_attempt REAL,
    next_attempt REAL NOT NULL DEFAULT 0,
    error TEXT,
    message_id TEXT
);
UPDATE integrations SET next_sync=last_success+10800 WHERE provider='gmail' AND last_success IS NOT NULL;
