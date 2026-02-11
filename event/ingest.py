"""Event ingest orchestrator. Single entry point for event ingestion + optional recompute."""

from dataclasses import dataclass
from typing import Optional, Any, Dict

from event.validator import validate
from event.store import append, INSERTED, DEDUP_SKIP, CONFLICT, INVALID
from scoring.recompute import recompute_user_score
from scoring.store import get_latest_score


@dataclass
class IngestResult:
    append_status: str  # inserted | dedup_skip | conflict | invalid
    event_id: str
    message: Optional[str] = None
    recompute_ran: bool = False
    score: Optional[Dict[str, Any]] = None  # {normalized_score, raw_score, computed_at} or None


def ingest_event(event: Dict[str, Any], db_path: Optional[str] = None) -> IngestResult:
    """
    Validate event, append to store. If INSERTED, triggers recompute_user_score.
    Returns append status, whether recompute ran, and current score snapshot.

    Prevents caller mistakes: recompute is triggered automatically on INSERTED only.
    """
    vr = validate(event)
    if not vr.valid:
        return IngestResult(
            append_status=INVALID,
            event_id=str(event.get("event_id", "")),
            message=vr.error_code or "validation_failed",
            recompute_ran=False,
            score=None,
        )

    ar = append(vr.event, db_path=db_path)

    if ar.status == INSERTED:
        user_id = vr.event.get("user_id", "")
        recompute_user_score(user_id, db_path=db_path)
        latest = get_latest_score(user_id, db_path=db_path)
        score = (
            {"normalized_score": latest[0], "raw_score": latest[1], "computed_at": latest[2]}
            if latest else None
        )
        return IngestResult(
            append_status=ar.status,
            event_id=ar.event_id,
            recompute_ran=True,
            score=score,
        )

    # DEDUP_SKIP, CONFLICT, INVALID (from store e.g. invalid occurred_at)
    return IngestResult(
        append_status=ar.status,
        event_id=ar.event_id,
        message=ar.message,
        recompute_ran=False,
        score=None,
    )
