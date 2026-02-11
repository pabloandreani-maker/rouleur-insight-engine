"""Integration tests for Phase 6: Rouleur Context Layer - dominant category and high intent segment."""

import os
import tempfile
import uuid
from datetime import datetime, timezone, timedelta

import pytest

from event.store import append, INSERTED
from scoring.recompute import recompute_user_score
from scoring.store import get_dashboard_stats


def _recent_occurred_at(offset_days: int = 1) -> str:
    """Occurred_at within last 30 days so it falls in scoring window."""
    t = datetime.now(timezone.utc) - timedelta(days=offset_days)
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _base_event(user_id: str, event_name: str, **overrides) -> dict:
    return {
        "event_id": str(uuid.uuid4()),
        "event_name": event_name,
        "event_version": 1,
        "occurred_at": _recent_occurred_at(),
        "user_id": user_id,
        "source": "web",
        "content_id": "content_1",
        **overrides,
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


def test_dominant_category_in_top_10(db_path: str) -> None:
    """Top 10 entries include main_category from most frequent category in window."""
    # User A: 3 gravel, 1 pro_racing -> dominant = gravel
    for i in range(3):
        ev = _base_event("usr_a", "article_view", category="gravel")
        assert append(ev, db_path=db_path).status == INSERTED
    ev = _base_event("usr_a", "article_view", category="pro_racing")
    assert append(ev, db_path=db_path).status == INSERTED

    # User B: 2 long_read, 2 culture -> first by count wins (implementation uses Counter)
    for _ in range(2):
        ev = _base_event("usr_b", "newsletter_click", category="long_read")
        assert append(ev, db_path=db_path).status == INSERTED
    for _ in range(2):
        ev = _base_event("usr_b", "newsletter_click", category="culture")
        assert append(ev, db_path=db_path).status == INSERTED

    recompute_user_score("usr_a", db_path=db_path)
    recompute_user_score("usr_b", db_path=db_path)

    stats = get_dashboard_stats(db_path=db_path)
    top_10 = stats["top_10"]
    by_user = {r["user_id"]: r for r in top_10}
    assert by_user["usr_a"]["main_category"] == "gravel"
    assert by_user["usr_b"]["main_category"] in ("long_read", "culture")


def test_dominant_category_none_when_no_category(db_path: str) -> None:
    """User with no category on events has main_category None (displayed as —)."""
    ev = _base_event("usr_no_cat", "article_view")  # no category in payload
    assert append(ev, db_path=db_path).status == INSERTED
    recompute_user_score("usr_no_cat", db_path=db_path)

    stats = get_dashboard_stats(db_path=db_path)
    top_10 = stats["top_10"]
    assert len(top_10) >= 1
    usr = next(r for r in top_10 if r["user_id"] == "usr_no_cat")
    assert usr.get("main_category") is None


def test_high_intent_no_purchase_included(db_path: str) -> None:
    """User with score>60, ≥3 newsletter clicks, no event_purchase appears in segment."""
    # 20 newsletter clicks -> raw 40 -> normalized 80 (> 60)
    for i in range(20):
        ev = _base_event("usr_high_intent", "newsletter_click")
        assert append(ev, db_path=db_path).status == INSERTED
    recompute_user_score("usr_high_intent", db_path=db_path)

    stats = get_dashboard_stats(db_path=db_path)
    segment = stats["high_intent_no_purchase"]
    user_ids = [r["user_id"] for r in segment]
    assert "usr_high_intent" in user_ids


def test_high_intent_excluded_when_event_purchase_present(db_path: str) -> None:
    """User with event_purchase in window is excluded from High Intent segment."""
    for i in range(20):
        ev = _base_event("usr_has_purchase", "newsletter_click")
        assert append(ev, db_path=db_path).status == INSERTED
    ev = _base_event("usr_has_purchase", "event_purchase")
    assert append(ev, db_path=db_path).status == INSERTED
    recompute_user_score("usr_has_purchase", db_path=db_path)

    stats = get_dashboard_stats(db_path=db_path)
    segment = stats["high_intent_no_purchase"]
    user_ids = [r["user_id"] for r in segment]
    assert "usr_has_purchase" not in user_ids


def test_high_intent_excluded_when_few_newsletter_clicks(db_path: str) -> None:
    """User with score>60 but <3 newsletter clicks is excluded."""
    # 20 article_views -> raw 20 -> normalized 40 (< 60). Need higher score.
    # 16 newsletter_clicks -> raw 32 -> normalized 64 (> 60), but only 16 clicks (>= 3)
    # Actually we need: score>60 AND nl_clicks >= 3. So 16 nl_clicks qualifies.
    # To exclude: nl_clicks < 3. Use 2 nl_clicks + many article_views.
    # raw = 2*2 + n*1. For normalized > 60: raw > 30. So n > 26. Use 27 article_views.
    for i in range(27):
        ev = _base_event("usr_few_clicks", "article_view")
        assert append(ev, db_path=db_path).status == INSERTED
    for i in range(2):
        ev = _base_event("usr_few_clicks", "newsletter_click")
        assert append(ev, db_path=db_path).status == INSERTED
    # raw = 27 + 4 = 31, normalized = 62 > 60, but nl_clicks = 2 < 3
    recompute_user_score("usr_few_clicks", db_path=db_path)

    stats = get_dashboard_stats(db_path=db_path)
    segment = stats["high_intent_no_purchase"]
    user_ids = [r["user_id"] for r in segment]
    assert "usr_few_clicks" not in user_ids
