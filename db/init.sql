CREATE TABLE IF NOT EXISTS seen_leads (
    lead_id TEXT PRIMARY KEY,
    created_time TIMESTAMPTZ,
    full_name TEXT,
    email TEXT,
    phone TEXT,
    fetched_at TIMESTAMPTZ DEFAULT NOW()
);
