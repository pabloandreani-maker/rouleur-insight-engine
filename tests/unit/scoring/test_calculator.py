"""Unit tests for score calculator."""

import pytest

from scoring.calculator import (
    calculate_score,
    ScoreConfig,
    ScoreResult,
)

ARTICLE_VIEW = {
    "event_id": "ev-1",
    "event_name": "article_view",
    "occurred_at": "2025-02-01T10:00:00.000Z",
}
NEWSLETTER_CLICK = {
    "event_id": "ev-2",
    "event_name": "newsletter_click",
    "occurred_at": "2025-02-02T10:00:00.000Z",
}


def test_no_events_score_zero() -> None:
    result = calculate_score([], ScoreConfig())
    assert result.raw_score == 0
    assert result.normalized_score == 0.0
    assert result.contributing_event_ids == []
    assert result.event_count == 0


def test_multiple_events_mixed_types() -> None:
    events = [
        ARTICLE_VIEW,
        NEWSLETTER_CLICK,
        {**ARTICLE_VIEW, "event_id": "ev-3", "occurred_at": "2025-02-03T10:00:00.000Z"},
    ]
    result = calculate_score(events, ScoreConfig())
    assert result.raw_score == 4
    assert result.normalized_score == 8.0
    assert result.contributing_event_ids == ["ev-1", "ev-2", "ev-3"]
    assert result.event_count == 3


def test_unknown_event_type_ignored() -> None:
    events = [
        ARTICLE_VIEW,
        {"event_id": "ev-unknown", "event_name": "unknown_type", "occurred_at": "2025-02-01T10:00:00.000Z"},
    ]
    result = calculate_score(events, ScoreConfig())
    assert result.raw_score == 1
    assert result.contributing_event_ids == ["ev-1"]
    assert result.event_count == 1


def test_events_outside_window_ignored() -> None:
    events = [
        {**ARTICLE_VIEW, "event_id": "ev-in", "occurred_at": "2025-02-15T10:00:00.000Z"},
        {**ARTICLE_VIEW, "event_id": "ev-out", "occurred_at": "2025-01-01T10:00:00.000Z"},
    ]
    config = ScoreConfig(window_start="2025-02-01T00:00:00.000Z", window_end="2025-03-01T00:00:00.000Z")
    result = calculate_score(events, config)
    assert result.raw_score == 1
    assert result.contributing_event_ids == ["ev-in"]
    assert result.event_count == 1


def test_normalization_cap_works() -> None:
    events = [{**ARTICLE_VIEW, "event_id": f"ev-{i}"} for i in range(60)]
    config = ScoreConfig(raw_min=0, raw_max=50)
    result = calculate_score(events, config)
    assert result.raw_score == 60
    assert result.normalized_score == 100.0
    assert result.event_count == 60


def test_deterministic_output_order() -> None:
    events = [
        {**NEWSLETTER_CLICK, "event_id": "ev-b", "occurred_at": "2025-02-02T10:00:00.000Z"},
        {**ARTICLE_VIEW, "event_id": "ev-a", "occurred_at": "2025-02-01T10:00:00.000Z"},
    ]
    r1 = calculate_score(events, ScoreConfig())
    r2 = calculate_score(reversed(events), ScoreConfig())
    assert r1.contributing_event_ids == r2.contributing_event_ids == ["ev-a", "ev-b"]
    assert r1.raw_score == r2.raw_score == 3
    assert r1.event_count == r2.event_count == 2


def test_config_validation_raw_max_must_exceed_raw_min() -> None:
    with pytest.raises(ValueError, match="raw_max must be > raw_min"):
        calculate_score([ARTICLE_VIEW], ScoreConfig(raw_min=50, raw_max=50))
    with pytest.raises(ValueError, match="raw_max must be > raw_min"):
        calculate_score([ARTICLE_VIEW], ScoreConfig(raw_min=60, raw_max=50))
