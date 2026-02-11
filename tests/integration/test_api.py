"""Integration tests for internal API endpoints."""

import os
import tempfile
from datetime import datetime, timezone, timedelta

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.internal import get_db_path
from event.ingest import ingest_event


def _recent_occurred_at() -> str:
    t = datetime.now(timezone.utc) - timedelta(days=1)
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def valid_event(user_id: str = "usr_abc123") -> dict:
    return {
        "event_id": "550e8400-e29b-41d4-a716-446655440000",
        "event_name": "article_view",
        "event_version": 1,
        "occurred_at": _recent_occurred_at(),
        "user_id": user_id,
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


@pytest.fixture
def client(db_path):
    app.dependency_overrides[get_db_path] = lambda: db_path
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_get_user_score_404(client, db_path) -> None:
    resp = client.get("/internal/users/usr_nonexistent/score")
    assert resp.status_code == 404
    assert "score not found" in resp.json().get("detail", "")


def test_get_user_score_success(client, db_path) -> None:
    ev = valid_event()
    ingest_event(ev, db_path=db_path)
    resp = client.get(f"/internal/users/{ev['user_id']}/score")
    assert resp.status_code == 200
    data = resp.json()
    assert data["user_id"] == ev["user_id"]
    assert "normalized_score" in data
    assert "raw_score" in data
    assert "computed_at" in data


def test_get_user_profile_404(client, db_path) -> None:
    resp = client.get("/internal/users/usr_nonexistent/profile")
    assert resp.status_code == 404


def test_get_user_profile_success(client, db_path) -> None:
    ev = valid_event()
    ingest_event(ev, db_path=db_path)
    resp = client.get(f"/internal/users/{ev['user_id']}/profile")
    assert resp.status_code == 200
    html = resp.text
    assert ev["user_id"] in html
    assert "Engagement Profile" in html
    assert "User Overview" in html
    assert "Behaviour Timeline" in html
    assert "CRM Data" in html


def test_get_user_timeline_empty(client, db_path) -> None:
    resp = client.get("/internal/users/usr_empty/timeline")
    assert resp.status_code == 200
    assert resp.json()["events"] == []


def test_get_dashboard_empty(client, db_path) -> None:
    resp = client.get("/internal/dashboard")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")
    html = resp.text
    assert "0" in html
    assert "Users with scores" in html
    assert "Score Distribution" in html
    assert "Top 10 Users" in html
    assert "Score &lt; 20" in html or "Score < 20" in html


def test_get_dashboard_with_data(client, db_path) -> None:
    ev = valid_event()
    ingest_event(ev, db_path=db_path)
    resp = client.get("/internal/dashboard")
    assert resp.status_code == 200
    html = resp.text
    assert "1" in html
    assert ev["user_id"] in html
    assert "Average score" in html


def test_get_user_timeline_ordered(client, db_path) -> None:
    ev1 = valid_event()
    ev2 = {
        **valid_event(),
        "event_id": "660e8400-e29b-41d4-a716-446655440001",
        "event_name": "newsletter_click",
        "occurred_at": (
            (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        ),
    }
    ingest_event(ev1, db_path=db_path)
    ingest_event(ev2, db_path=db_path)

    resp = client.get(f"/internal/users/{ev1['user_id']}/timeline")
    assert resp.status_code == 200
    events = resp.json()["events"]
    assert len(events) == 2
    assert events[0]["event_id"] == ev2["event_id"]
    assert events[1]["event_id"] == ev1["event_id"]
    for e in events:
        assert "event_id" in e
        assert "event_name" in e
        assert "occurred_at" in e
        assert "source" in e
        assert "content_id" in e
