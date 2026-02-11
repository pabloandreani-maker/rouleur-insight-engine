"""Integration tests for ingest_event orchestrator."""

import os
import tempfile
from datetime import datetime, timezone, timedelta

import pytest

from event.ingest import ingest_event, IngestResult


def _recent_occurred_at() -> str:
    t = datetime.now(timezone.utc) - timedelta(days=1)
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def valid_event() -> dict:
    return {
        "event_id": "550e8400-e29b-41d4-a716-446655440000",
        "event_name": "article_view",
        "event_version": 1,
        "occurred_at": _recent_occurred_at(),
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


def test_ingest_event_inserted_triggers_recompute(db_path: str) -> None:
    result = ingest_event(valid_event(), db_path=db_path)
    assert result.append_status == "inserted"
    assert result.recompute_ran
    assert result.score is not None
    assert result.score["normalized_score"] == 2.0
    assert result.score["raw_score"] == 1.0


def test_ingest_event_dedup_skip_no_recompute(db_path: str) -> None:
    ev = valid_event()
    ingest_event(ev, db_path=db_path)
    result = ingest_event(ev, db_path=db_path)
    assert result.append_status == "dedup_skip"
    assert not result.recompute_ran
    assert result.score is None


def test_ingest_event_conflict_no_recompute(db_path: str) -> None:
    ev = valid_event()
    ingest_event(ev, db_path=db_path)
    conflict = {**ev, "content_id": "art_different"}
    result = ingest_event(conflict, db_path=db_path)
    assert result.append_status == "conflict"
    assert not result.recompute_ran
    assert result.score is None


def test_ingest_event_invalid_no_recompute(db_path: str) -> None:
    invalid_ev = {**valid_event(), "event_name": "unknown_type"}
    result = ingest_event(invalid_ev, db_path=db_path)
    assert result.append_status == "invalid"
    assert not result.recompute_ran
    assert result.score is None
