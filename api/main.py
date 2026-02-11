"""Rouleur Insight Engine - FastAPI application."""

import os
import sqlite3
from pathlib import Path

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from api.internal import router as internal_router

FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


def _get_db_path() -> str:
    path = os.environ.get("DATABASE_URL", "rouleur.db")
    return os.path.abspath(path) if not os.path.isabs(path) else path


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: log database path and data counts."""
    db_path = _get_db_path()
    print(f"[Rouleur] Database: {db_path}")
    users = 0
    events = 0
    demo_sample = []
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.execute("SELECT COUNT(*) FROM user_scores")
        users = cur.fetchone()[0]
        cur = conn.execute("SELECT COUNT(*) FROM events")
        events = cur.fetchone()[0]
        cur = conn.execute(
            "SELECT user_id FROM user_scores WHERE user_id LIKE 'demo_usr_%' LIMIT 3"
        )
        demo_sample = [r[0] for r in cur.fetchall()]
        conn.close()
    except sqlite3.OperationalError as e:
        if "no such table" in str(e).lower():
            print(f"[Rouleur] Database empty (run scripts/demo or ingest events first)")
        else:
            print(f"[Rouleur] Startup check warning: {e}")
    except Exception as e:
        print(f"[Rouleur] Startup check warning: {e}")
    print(f"[Rouleur] user_scores: {users} users | events: {events} rows")
    if demo_sample:
        print(f"[Rouleur] Demo users (sample): {', '.join(demo_sample)}")
    yield
    # shutdown (none)


app = FastAPI(title="Rouleur Insight Engine", version="0.1.0", lifespan=lifespan)
app.include_router(internal_router, prefix="/internal", tags=["internal"])
if FRONTEND_DIST.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIST)), name="static")


def main() -> None:
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
