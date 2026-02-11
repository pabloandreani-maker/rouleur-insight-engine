-- Rouleur Insight Engine - Initial schema
-- Phase 2: events table
-- Idempotent: safe to run init_schema() multiple times

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    event_name TEXT NOT NULL,
    event_version INTEGER NOT NULL,
    occurred_at TEXT NOT NULL,  -- UTC ISO 8601
    user_id TEXT NOT NULL,
    source TEXT NOT NULL,
    content_id TEXT NOT NULL,
    raw_payload TEXT NOT NULL,  -- Canonical JSON (sorted keys)
    created_at TEXT NOT NULL DEFAULT (datetime('now','utc'))  -- UTC ISO 8601
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_events_event_id ON events(event_id);
CREATE INDEX IF NOT EXISTS idx_events_user_occurred ON events(user_id, occurred_at);
