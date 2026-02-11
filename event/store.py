"""Event store. Append-only persistence with deduplication by event_id."""

import json
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional

INSERTED = "inserted"
def _resolve_db_path() -> str:
    p = os.environ.get("DATABASE_URL", "rouleur.db")
    return os.path.abspath(p) if not os.path.isabs(p) else p
DEFAULT_DB_PATH = _resolve_db_path()
DEDUP_SKIP = "dedup_skip"
CONFLICT = "conflict"
INVALID = "invalid"


def _normalize_occurred_at(value: Any) -> str:
    """
    Parse occurred_at, convert to UTC, return ISO 8601 with Z suffix.
    Raises ValueError if invalid or unparsable.
    """
    if value is None or not isinstance(value, str):
        raise ValueError("occurred_at must be a non-empty string")
    s = value.strip()
    if not s:
        raise ValueError("occurred_at must be non-empty")

    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("occurred_at is not valid ISO 8601") from None

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    utc = dt.astimezone(timezone.utc)
    return utc.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _canonical_payload(event: Dict[str, Any]) -> str:
    """Canonical JSON serialization: sorted keys, no extra whitespace.
    Prevents false CONFLICT from key ordering differences."""
    return json.dumps(event, sort_keys=True, separators=(",", ":"))


def _utc_now_iso() -> str:
    """Current UTC time as ISO 8601 string."""
    from datetime import datetime
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


@dataclass
class InsertResult:
    status: str  # inserted | dedup_skip | conflict
    event_id: str
    message: Optional[str] = None


def _get_connection(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    """
    Apply migrations in deterministic sorted order by filename (000, 001, 002, ...).
    Uses schema_migrations table to avoid re-applying the same migration.
    """
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (filename TEXT PRIMARY KEY)"
    )
    migrations_dir = Path(__file__).resolve().parent.parent / "migrations"
    for path in sorted(migrations_dir.glob("*.sql")):
        filename = path.name
        row = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE filename = ?", (filename,)
        ).fetchone()
        if row is not None:
            continue
        with open(path) as f:
            conn.executescript(f.read())
        conn.execute("INSERT INTO schema_migrations (filename) VALUES (?)", (filename,))
    conn.commit()


def append(event: Dict[str, Any], db_path: Optional[str] = None) -> InsertResult:
    """
    Append event to store. Idempotent for identical payloads.

    - New event_id: insert, return INSERTED.
    - Existing event_id, same payload (canonical): no-op, return DEDUP_SKIP.
    - Existing event_id, different payload: reject, return CONFLICT.

    UTC / ISO 8601:
    - occurred_at: parsed, converted to UTC, stored as ISO 8601 with Z suffix.
    - created_at: set to current UTC ISO 8601 on insert.
    - Invalid occurred_at: return INVALID status.
    """
    event_id = str(event.get("event_id", ""))
    try:
        normalized_occurred = _normalize_occurred_at(event.get("occurred_at"))
    except ValueError:
        return InsertResult(status=INVALID, event_id=event_id, message="invalid_occurred_at")

    event_normalized = {**event, "occurred_at": normalized_occurred}
    raw_payload = _canonical_payload(event_normalized)
    path = db_path or DEFAULT_DB_PATH

    conn = _get_connection(path)
    try:
        init_schema(conn)
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute(
                "SELECT event_id, raw_payload FROM events WHERE event_id = ?",
                (event_id,),
            ).fetchone()

            if row is None:
                conn.execute(
                    """INSERT INTO events (
                        event_id, event_name, event_version, occurred_at,
                        user_id, source, content_id, raw_payload, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        event_id,
                        event.get("event_name"),
                        event.get("event_version"),
                        normalized_occurred,
                        event.get("user_id"),
                        event.get("source"),
                        event.get("content_id"),
                        raw_payload,
                        _utc_now_iso(),
                    ),
                )
                conn.commit()
                return InsertResult(status=INSERTED, event_id=event_id)

            existing_payload = row["raw_payload"]
            if existing_payload == raw_payload:
                conn.rollback()
                return InsertResult(status=DEDUP_SKIP, event_id=event_id)

            conn.rollback()
            return InsertResult(
                status=CONFLICT,
                event_id=event_id,
                message="payload_mismatch",
            )
        except Exception:
            conn.rollback()
            raise
    finally:
        conn.close()


def get_events_for_user(
    user_id: str,
    window_start: str,
    window_end: str,
    db_path: Optional[str] = None,
) -> list:
    """
    Fetch events for user within [window_start, window_end).
    Returns list of event dicts with event_id, event_name, occurred_at.
    """
    path = db_path or DEFAULT_DB_PATH
    conn = _get_connection(path)
    try:
        init_schema(conn)
        rows = conn.execute(
            """SELECT event_id, event_name, occurred_at, raw_payload
               FROM events
               WHERE user_id = ? AND occurred_at >= ? AND occurred_at < ?
               ORDER BY occurred_at, event_id""",
            (user_id, window_start, window_end),
        ).fetchall()
        out = []
        for row in rows:
            try:
                ev = json.loads(row["raw_payload"])
                out.append(ev)
            except (json.JSONDecodeError, TypeError):
                out.append({
                    "event_id": row["event_id"],
                    "event_name": row["event_name"],
                    "occurred_at": row["occurred_at"],
                })
        return out
    finally:
        conn.close()


def get_timeline_for_user(user_id: str, db_path: Optional[str] = None) -> list:
    """
    Fetch all events for user, ordered by occurred_at ascending.
    Returns list of {event_id, event_name, occurred_at, source, content_id}.
    """
    path = db_path or DEFAULT_DB_PATH
    conn = _get_connection(path)
    try:
        init_schema(conn)
        rows = conn.execute(
            """SELECT event_id, event_name, occurred_at, source, content_id
               FROM events
               WHERE user_id = ?
               ORDER BY occurred_at ASC, event_id""",
            (user_id,),
        ).fetchall()
        return [
            {
                "event_id": row["event_id"],
                "event_name": row["event_name"],
                "occurred_at": row["occurred_at"],
                "source": row["source"],
                "content_id": row["content_id"],
            }
            for row in rows
        ]
    finally:
        conn.close()
