CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('ask', 'review')),
    created TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    input TEXT NOT NULL,
    output TEXT NOT NULL,
    findings INTEGER,
    llm_calls INTEGER NOT NULL,
    tokens INTEGER NOT NULL,
    seconds REAL NOT NULL,
    stop_reason TEXT,
    rating INTEGER CHECK (rating IN (0, 1)),
    saved_path TEXT
);
