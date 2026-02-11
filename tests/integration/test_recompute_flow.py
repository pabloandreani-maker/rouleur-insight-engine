"""Integration tests for recompute flow."""

import os
import tempfile
from datetime import datetime, timezone, timedelta

import pytest

from event.store import append, INSERTED, DEDUP_SKIP, CONFLICT
from scoring.recompute import recompute_user_score
from scoring.store import get_latest_score


def _recent_occurred_at() -> str:
    """Occurred_at within last 30 days so it falls in scoring window."""
    t = datetime.now(timezone.utc) - timedelta(days=1)
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def valid_event(occurred_at=None) -> dict:
    return {
        "event_id": "550e8400-e29b-41d4-a716-446655440000",
        "event_name": "article_view",
        "event_version": 1,
        "occurred_at": occurred_at or _recent_occurred_at(),
        "user_id": "usr_abc123",
        "source": "web",
        "content_id": "art_12345",
    }


@pytest.fixture
def db_path():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    yield path
    try:
        os.unlink(path)
    except OSError:
        pass


def test_insert_event_then_recompute_score_created(db_path: str) -> None:
    ev = valid_event()
    result = append(ev, db_path=db_path)
    assert result.status == INSERTED

    recompute_user_score(ev["user_id"], db_path=db_path)

    score = get_latest_score(ev["user_id"], db_path=db_path)
    assert score is not None
    assert score[0] == 2.0  # normalized: 1/50*100
    assert score[1] == 1.0  # raw: 1 article_view


def test_insert_second_event_score_updated(db_path: str) -> None:
    ev = valid_event()
    append(ev, db_path=db_path)
    recompute_user_score(ev["user_id"], db_path=db_path)

    second = {
        **valid_event(),
        "event_id": "660e8400-e29b-41d4-a716-446655440001",
        "event_name": "newsletter_click",
    }
    result = append(second, db_path=db_path)
    assert result.status == INSERTED

    recompute_user_score(ev["user_id"], db_path=db_path)

    score = get_latest_score(ev["user_id"], db_path=db_path)
    assert score is not None
    assert score[0] == 6.0  # normalized: 3/50*100
    assert score[1] == 3.0  # raw: 1 article_view + 2 newsletter_click


def test_duplicate_event_dedup_skip_no_recompute(db_path: str) -> None:
    ev = valid_event()
    append(ev, db_path=db_path)
    recompute_user_score(ev["user_id"], db_path=db_path)
    score_before = get_latest_score(ev["user_id"], db_path=db_path)

    result = append(ev, db_path=db_path)
    assert result.status == DEDUP_SKIP
    # Do NOT call recompute - simulate caller only calling on INSERTED

    score_after = get_latest_score(ev["user_id"], db_path=db_path)
    assert score_after[0] == score_before[0]
    assert score_after[1] == score_before[1]


def test_recompute_twice_same_events_no_duplicate_audit(db_path: str) -> None:
    """Second recompute with unchanged score does not add duplicate audit."""
    ev = valid_event()
    append(ev, db_path=db_path)
    recompute_user_score(ev["user_id"], db_path=db_path)

    import sqlite3
    conn = sqlite3.connect(db_path)
    count_before = conn.execute("SELECT COUNT(*) FROM score_audit WHERE user_id = ?", (ev["user_id"],)).fetchone()[0]
    conn.close()

    recompute_user_score(ev["user_id"], db_path=db_path)

    conn = sqlite3.connect(db_path)
    count_after = conn.execute("SELECT COUNT(*) FROM score_audit WHERE user_id = ?", (ev["user_id"],)).fetchone()[0]
    conn.close()
    assert count_after == count_before


def test_conflict_no_recompute(db_path: str) -> None:
    ev = valid_event()
    append(ev, db_path=db_path)
    recompute_user_score(ev["user_id"], db_path=db_path)
    score_before = get_latest_score(ev["user_id"], db_path=db_path)

    conflict_event = {**ev, "content_id": "art_different"}
    result = append(conflict_event, db_path=db_path)
    assert result.status == CONFLICT
    # Do NOT call recompute

    score_after = get_latest_score(ev["user_id"], db_path=db_path)
    assert score_after[0] == score_before[0]
    assert score_after[1] == score_before[1]
