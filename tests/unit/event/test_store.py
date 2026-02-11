"""Unit tests for event store."""

import tempfile
import pytest

from event.store import append, InsertResult, INSERTED, DEDUP_SKIP, CONFLICT, INVALID

VALID_EVENT = {
    "event_id": "550e8400-e29b-41d4-a716-446655440000",
    "event_name": "article_view",
    "event_version": 1,
    "occurred_at": "2025-02-11T14:30:00.000Z",
    "user_id": "usr_abc123",
    "source": "web",
    "content_id": "art_12345",
}


@pytest.fixture
def db_path():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    yield path
    import os
    try:
        os.unlink(path)
    except OSError:
        pass


def test_successful_insert(db_path: str) -> None:
    result = append(VALID_EVENT, db_path=db_path)
    assert result.status == INSERTED
    assert result.event_id == "550e8400-e29b-41d4-a716-446655440000"


def test_duplicate_same_payload(db_path: str) -> None:
    append(VALID_EVENT, db_path=db_path)
    result = append(VALID_EVENT, db_path=db_path)
    assert result.status == DEDUP_SKIP
    assert result.event_id == "550e8400-e29b-41d4-a716-446655440000"


def test_duplicate_different_payload(db_path: str) -> None:
    append(VALID_EVENT, db_path=db_path)
    different = {**VALID_EVENT, "content_id": "art_different"}
    result = append(different, db_path=db_path)
    assert result.status == CONFLICT
    assert result.event_id == "550e8400-e29b-41d4-a716-446655440000"
    assert result.message == "payload_mismatch"


def test_occurred_at_timezone_normalized_to_utc_z(db_path: str) -> None:
    """Input with timezone offset is normalized to UTC Z format."""
    event_est = {
        **VALID_EVENT,
        "occurred_at": "2025-02-11T09:30:00-05:00",  # EST = 14:30 UTC
    }
    result = append(event_est, db_path=db_path)
    assert result.status == INSERTED

    import sqlite3
    conn = sqlite3.connect(db_path)
    row = conn.execute("SELECT occurred_at FROM events WHERE event_id = ?", (VALID_EVENT["event_id"],)).fetchone()
    conn.close()
    stored = row[0]
    assert stored.endswith("Z")
    assert "2025-02-11T14:30:00" in stored


def test_occurred_at_stored_always_ends_with_z(db_path: str) -> None:
    """Stored occurred_at always ends with Z."""
    for i, occ in enumerate(["2025-02-11T14:30:00Z", "2025-02-11T14:30:00+00:00", "2025-02-11T15:30:00+01:00"]):
        ev = {**VALID_EVENT, "event_id": f"550e8400-e29b-41d4-a716-44665544000{i}", "occurred_at": occ}
        append(ev, db_path=db_path)

    import sqlite3
    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT occurred_at FROM events").fetchall()
    conn.close()
    for (stored,) in rows:
        assert stored.endswith("Z"), f"expected Z suffix, got {stored}"


def test_occurred_at_invalid_rejected(db_path: str) -> None:
    """Invalid or unparsable occurred_at returns INVALID."""
    bad = {**VALID_EVENT, "occurred_at": "not-a-date"}
    result = append(bad, db_path=db_path)
    assert result.status == INVALID
    assert result.message == "invalid_occurred_at"


def test_canonical_payload_same_logical_different_key_order(db_path: str) -> None:
    """Different key order but same data must yield DEDUP_SKIP, not CONFLICT."""
    append(VALID_EVENT, db_path=db_path)
    # Same keys/values, different order
    reordered = {
        "content_id": "art_12345",
        "event_id": "550e8400-e29b-41d4-a716-446655440000",
        "event_name": "article_view",
        "event_version": 1,
        "occurred_at": "2025-02-11T14:30:00.000Z",
        "source": "web",
        "user_id": "usr_abc123",
    }
    result = append(reordered, db_path=db_path)
    assert result.status == DEDUP_SKIP
