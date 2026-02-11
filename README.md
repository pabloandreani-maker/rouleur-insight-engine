# Rouleur Insight Engine

Behavioral intelligence and engagement scoring system for premium media.

## Project Structure

- `event/` — Event validation, deduplication, ingestion, storage
- `scoring/` — Score calculation, normalization, replay, audit
- `api/` — HTTP handlers
- `schemas/` — Event schema definitions and registry
- `config/` — Configuration
- `scripts/` — Dev, run, test scripts
- `tests/` — Unit, integration, e2e tests

## Prerequisites

- Python 3.11+

## Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Run

```bash
./scripts/dev   # Setup venv + install deps
./scripts/run   # Start API server (uvicorn on port 8000)
./scripts/test  # Run tests
```

Internal API (no auth in V1):
- `GET /internal/users/{user_id}/score` — score or 404
- `GET /internal/users/{user_id}/timeline` — events ordered by occurred_at
- `GET /internal/dashboard` — internal dashboard UI (stats, histogram, tables)

## V1 Event Types

- `article_view` (schema v1)
- `newsletter_click` (schema v1)

See [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) and [ARCHITECTURE.md](ARCHITECTURE.md) for specifications.
