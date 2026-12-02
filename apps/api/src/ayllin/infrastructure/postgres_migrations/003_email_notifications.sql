CREATE TABLE IF NOT EXISTS seen_vacancy_emails (
    external_id TEXT PRIMARY KEY,
    first_seen DOUBLE PRECISION NOT NULL
);
INSERT INTO seen_vacancy_emails SELECT external_id,seen_at FROM imported_items WHERE provider='gmail' AND kind='email' ON CONFLICT(external_id) DO NOTHING;
CREATE TABLE IF NOT EXISTS vacancy_email_history (
    external_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    sender TEXT NOT NULL,
    received_at DOUBLE PRECISION,
    source_url TEXT,
    first_seen DOUBLE PRECISION NOT NULL
);
INSERT INTO vacancy_email_history SELECT external_id,title,context,starts_at,source_url,seen_at FROM imported_items WHERE provider='gmail' AND kind='email' ON CONFLICT(external_id) DO NOTHING;
CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    created_at DOUBLE PRECISION NOT NULL,
    new_count INTEGER NOT NULL,
    discord_state TEXT NOT NULL,
    last_attempt DOUBLE PRECISION,
    next_attempt DOUBLE PRECISION NOT NULL DEFAULT 0,
    error TEXT,
    message_id TEXT
);
UPDATE integrations SET next_sync=last_success+10800 WHERE provider='gmail' AND last_success IS NOT NULL;
