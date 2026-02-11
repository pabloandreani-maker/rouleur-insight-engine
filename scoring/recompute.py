"""Recompute flow. Triggers score calculation and persistence after event ingestion."""

from datetime import datetime, timezone, timedelta
from typing import Optional

from event.store import get_events_for_user, _get_connection, init_schema, DEFAULT_DB_PATH
from scoring.calculator import calculate_score, ScoreConfig
from scoring.store import get_latest_score, save_score


def _day_aligned_window(days: int = 30) -> tuple:
    """
    Day-aligned 30-day window.
    window_end = floor(now_utc to day)
    window_start = window_end - 30 days
    Both as ISO 8601 UTC strings.
    """
    now = datetime.now(timezone.utc)
    window_end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    window_start = window_end - timedelta(days=days)
    return (
        window_start.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        window_end.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
    )


def recompute_user_score(user_id: str, db_path: Optional[str] = None) -> None:
    """
    Fetch events for user within 30-day day-aligned window,
    compute score, persist to user_scores, write audit if score changed.

    Runs score upsert + audit insert in ONE transaction.
    Call only after INSERTED (not after DEDUP_SKIP or CONFLICT).
    """
    path = db_path or DEFAULT_DB_PATH
    window_start, window_end = _day_aligned_window(30)
    events = get_events_for_user(user_id, window_start, window_end, path)

    config = ScoreConfig(
        raw_min=0,
        raw_max=50,
        window_start=window_start,
        window_end=window_end,
    )
    result = calculate_score(events, config)

    conn = _get_connection(path)
    try:
        init_schema(conn)
        conn.execute("BEGIN IMMEDIATE")
        try:
            previous = get_latest_score(user_id, conn=conn)
            previous_normalized = previous[0] if previous else None
            save_score(
                user_id=user_id,
                normalized_score=result.normalized_score,
                raw_score=result.raw_score,
                raw_min=config.raw_min,
                raw_max=config.raw_max,
                contributing_event_ids=result.contributing_event_ids,
                previous_normalized=previous_normalized,
                trigger_reason="event_ingestion",
                conn=conn,
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    finally:
        conn.close()
