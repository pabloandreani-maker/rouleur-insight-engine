-- Rouleur Insight Engine - Scores schema
-- Phase 4: user_scores, score_audit
-- Idempotent: safe to run multiple times

CREATE TABLE IF NOT EXISTS user_scores (
    user_id TEXT PRIMARY KEY,
    normalized_score REAL NOT NULL,
    raw_score REAL NOT NULL,
    computed_at TEXT NOT NULL,
    raw_min REAL NOT NULL,
    raw_max REAL NOT NULL,
    normalization_version TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS score_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    previous_score REAL,
    new_score REAL NOT NULL,
    raw_score REAL NOT NULL,
    raw_min REAL NOT NULL,
    raw_max REAL NOT NULL,
    normalization_version TEXT NOT NULL,
    contributing_event_ids TEXT NOT NULL,
    recalculation_timestamp TEXT NOT NULL,
    trigger_reason TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_score_audit_user ON score_audit(user_id);
