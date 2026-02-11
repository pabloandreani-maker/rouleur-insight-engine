"""Internal API endpoints."""

import os
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse

from scoring.store import get_latest_score, get_dashboard_stats, get_user_profile
from event.store import get_timeline_for_user
from api.dashboard import render_dashboard
from api.profile import render_profile

router = APIRouter()


def get_db_path() -> str:
    path = os.environ.get("DATABASE_URL", "rouleur.db")
    return os.path.abspath(path) if not os.path.isabs(path) else path


@router.get("/users/{user_id}/score")
def get_user_score(user_id: str, db_path: str = Depends(get_db_path)):
    """
    Returns user_id, normalized_score, raw_score, computed_at.
    404 if no score exists.
    """
    score = get_latest_score(user_id, db_path=db_path)
    if score is None:
        raise HTTPException(status_code=404, detail="score not found")
    return {
        "user_id": user_id,
        "normalized_score": score[0],
        "raw_score": score[1],
        "computed_at": score[2],
    }


@router.get("/users/{user_id}/timeline")
def get_user_timeline(user_id: str, db_path: str = Depends(get_db_path)):
    """
    Returns ordered list of events: event_id, event_name, occurred_at, source, content_id.
    Ordered by occurred_at ascending.
    """
    events = get_timeline_for_user(user_id, db_path=db_path)
    return {"events": events}


@router.get("/users/{user_id}/profile", response_class=HTMLResponse)
def get_user_profile_page(user_id: str, db_path: str = Depends(get_db_path)):
    """User profile page: overview, timeline, engagement breakdown, CRM placeholder."""
    profile = get_user_profile(user_id, db_path=db_path)
    if profile is None:
        raise HTTPException(status_code=404, detail="User not found")
    return render_profile(profile)


@router.get("/dashboard", response_class=HTMLResponse)
def get_dashboard(request: Request, db_path: str = Depends(get_db_path)):
    """
    Internal dashboard: summary stats, histogram, top 10 users, users with score < 20.
    Supports query params for filtering.
    """
    params = request.query_params
    stats = get_dashboard_stats(db_path=db_path, filters=params)
    return render_dashboard(stats, filter_params=params)
