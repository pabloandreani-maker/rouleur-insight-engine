"""Score calculator. Pure function: no DB access."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

# V1 weights per event type. event_purchase weight=0 (tracked but not scored).
WEIGHTS = {"article_view": 1, "newsletter_click": 2, "event_purchase": 0}


@dataclass
class ScoreConfig:
    raw_min: float = 0
    raw_max: float = 50
    window_start: Optional[str] = None  # ISO 8601 UTC, inclusive
    window_end: Optional[str] = None    # ISO 8601 UTC, exclusive


@dataclass
class ScoreResult:
    raw_score: float
    normalized_score: float
    contributing_event_ids: List[str]
    event_count: int


def _parse_utc_iso(s: str) -> Optional[datetime]:
    """Parse ISO 8601 string to UTC datetime. Returns None if unparsable."""
    if not s or not isinstance(s, str):
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (ValueError, TypeError):
        return None


def _in_window(
    occurred_at: Optional[datetime],
    window_start: Optional[datetime],
    window_end: Optional[datetime],
) -> bool:
    """True if occurred_at is in [window_start, window_end). Uses datetime comparison."""
    if window_start is None and window_end is None:
        return True
    if occurred_at is None:
        return False
    if window_start is not None and occurred_at < window_start:
        return False
    if window_end is not None and occurred_at >= window_end:
        return False
    return True


def _get_weight(event_name: str) -> float:
    """Unknown event_name returns 0; such events are excluded from scoring."""
    return WEIGHTS.get(event_name, 0)


def _normalize(raw: float, raw_min: float, raw_max: float) -> float:
    if raw_max <= raw_min:
        return 0.0
    normalized = (raw - raw_min) / (raw_max - raw_min) * 100
    return round(min(100.0, max(0.0, normalized)), 2)


def _validate_config(cfg: ScoreConfig) -> None:
    if cfg.raw_max <= cfg.raw_min:
        raise ValueError(f"raw_max must be > raw_min, got raw_min={cfg.raw_min} raw_max={cfg.raw_max}")


def calculate_score(events: List[Dict[str, Any]], config: Optional[ScoreConfig] = None) -> ScoreResult:
    """
    Pure scoring function. No database access.

    Input: events (normalized; optionally pre-filtered by window).
    Output: ScoreResult with raw_score, normalized_score, contributing_event_ids, event_count.

    Unknown event types: event_name not in WEIGHTS is ignored (weight 0); excluded from scoring.
    Window: if config has window_start/window_end, events outside [start, end) are ignored.
    Time comparison: occurred_at parsed to datetime (UTC); string comparison not used.
    contributing_event_ids: deterministic order by occurred_at, then event_id.
    """
    cfg = config or ScoreConfig()
    _validate_config(cfg)

    window_start = _parse_utc_iso(cfg.window_start) if cfg.window_start else None
    window_end = _parse_utc_iso(cfg.window_end) if cfg.window_end else None

    filtered = []
    for e in events:
        occurred_dt = _parse_utc_iso(str(e.get("occurred_at", "")))
        if not _in_window(occurred_dt, window_start, window_end):
            continue
        if _get_weight(str(e.get("event_name", ""))) <= 0:
            continue
        filtered.append(e)

    filtered.sort(key=lambda e: (
        _parse_utc_iso(str(e.get("occurred_at", ""))) or datetime.min.replace(tzinfo=timezone.utc),
        e.get("event_id", ""),
    ))

    contributing_event_ids = [str(e.get("event_id", "")) for e in filtered]
    raw_score = sum(_get_weight(str(e.get("event_name", ""))) for e in filtered)
    normalized_score = _normalize(raw_score, cfg.raw_min, cfg.raw_max)

    return ScoreResult(
        raw_score=raw_score,
        normalized_score=normalized_score,
        contributing_event_ids=contributing_event_ids,
        event_count=len(filtered),
    )
