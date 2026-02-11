#!/usr/bin/env python3
"""
Generate realistic demo data for Rouleur Insight Engine presentations.

Usage:
    python scripts/generate_demo_data.py [--reset] [--db PATH]

Uses ingest_event() to insert events properly. Deterministic output with fixed seed.
"""

import argparse
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from random import Random
from typing import List, Optional, Tuple

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from event.ingest import ingest_event
from event.store import _get_connection, init_schema, DEFAULT_DB_PATH
from scoring.store import get_dashboard_stats

SEED = 42
TOTAL_USERS = 150

CATEGORY_DISTRIBUTION = {
    "gravel": 0.35,
    "culture": 0.20,
    "events": 0.15,
    "pro_racing": 0.15,
    "long_read": 0.10,
    "interviews": 0.05,
}

# Target score bucket distribution (normalized_score ranges)
# raw: >40 | 30-40 | 20-30 | 10-20 | <10
SCORE_BUCKETS = [
    (">80", 20, 41, 50),   # raw 41-50
    ("60-80", 25, 31, 40), # raw 31-40
    ("40-60", 40, 21, 30), # raw 21-30
    ("20-40", 35, 11, 20), # raw 11-20
    ("<20", 30, 1, 10),    # raw 1-10
]
# 20+25+40+35+30 = 150

LIKELY_TO_ATTEND_COUNT = (8, 12)   # min, max
AT_RISK_COUNT = (25, 35)


def _day_aligned_window(days: int = 30) -> tuple:
    now = datetime.now(timezone.utc)
    window_end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    window_start = window_end - timedelta(days=days)
    return window_start, window_end


def _occurred_at_in_range(start_dt: datetime, end_dt: datetime, rng: Random) -> str:
    """Random ISO 8601 timestamp within [start_dt, end_dt)."""
    delta = (end_dt - start_dt).total_seconds()
    sec = rng.uniform(0, max(0, delta - 1))
    dt = start_dt + timedelta(seconds=sec)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _base_event(
    user_id: str,
    event_name: str,
    occurred_at: str,
    category: Optional[str] = None,
    content_id: str = "art_1",
) -> dict:
    ev = {
        "event_id": str(uuid.uuid4()),
        "event_name": event_name,
        "event_version": 1,
        "occurred_at": occurred_at,
        "user_id": user_id,
        "source": "web",
        "content_id": content_id,
    }
    if category:
        ev["category"] = category
    if event_name == "event_purchase":
        ev["content_id"] = "evt_demo_001"
    return ev


def reset_database(db_path: str) -> None:
    """Clear events, user_scores, and score_audit tables."""
    conn = _get_connection(db_path)
    try:
        init_schema(conn)
        conn.execute("DELETE FROM score_audit")
        conn.execute("DELETE FROM user_scores")
        conn.execute("DELETE FROM events")
        conn.commit()
    finally:
        conn.close()


def assign_category(rng: Random) -> str:
    r = rng.random()
    cumul = 0
    for cat, pct in CATEGORY_DISTRIBUTION.items():
        cumul += pct
        if r < cumul:
            return cat
    return "gravel"


def generate_raw_score_from_events(
    target_raw_min: int,
    target_raw_max: int,
    rng: Random,
    require_nl_clicks: int = 0,
    allow_purchase: bool = True,
) -> Tuple[List[Tuple[str, int]], bool]:
    """
    Return list of (event_name, weight) to achieve target raw score.
    Weight: article_view=1, newsletter_click=2, event_purchase=0.
    Returns (events, has_purchase).
    """
    target = rng.randint(target_raw_min, target_raw_max)
    events = []
    raw = 0
    has_purchase = False

    # Ensure newsletter clicks if required
    nl_needed = max(0, require_nl_clicks)
    for _ in range(nl_needed):
        events.append(("newsletter_click", 2))
        raw += 2

    # Fill remaining with mixed events
    while raw < target:
        # Prefer newsletter_click for variety; avoid event_purchase unless we have headroom
        choice = rng.choice(
            [
                "article_view",
                "article_view",
                "newsletter_click",
                "event_purchase" if allow_purchase and raw + 5 <= target_raw_max else "article_view",
            ]
        )
        if choice == "article_view":
            events.append(("article_view", 1))
            raw += 1
        elif choice == "newsletter_click":
            events.append(("newsletter_click", 2))
            raw += 2
        elif choice == "event_purchase":
            events.append(("event_purchase", 0))
            has_purchase = True

    # Trim if over (don't remove required newsletter_clicks)
    nl_count = sum(1 for e, _ in events if e == "newsletter_click")
    while raw > target_raw_max and events:
        last = events[-1]
        if last[0] == "newsletter_click" and nl_count <= require_nl_clicks:
            break  # can't remove required nl_clicks
        if last[1] <= raw - target_raw_max:
            raw -= last[1]
            if last[0] == "newsletter_click":
                nl_count -= 1
            if last[0] == "event_purchase":
                has_purchase = False
            events.pop()
        else:
            break

    return events, has_purchase


def build_user_plan(rng: Random) -> list[dict]:
    """Build 150 user plans with score bucket, category, and special flags."""
    plans = []
    bucket_pools = []
    for label, count, raw_lo, raw_hi in SCORE_BUCKETS:
        bucket_pools.extend([(label, raw_lo, raw_hi)] * count)

    rng.shuffle(bucket_pools)

    # Reserve slots for Likely to Attend (from >60 buckets) and At Risk
    likely_indices = set(rng.sample(
        [i for i, p in enumerate(bucket_pools) if p[0] in (">80", "60-80")],
        k=rng.randint(LIKELY_TO_ATTEND_COUNT[0], LIKELY_TO_ATTEND_COUNT[1]),
    ))
    at_risk_pool = [i for i, p in enumerate(bucket_pools) if p[0] == "<20"]
    at_risk_indices = set(rng.sample(
        at_risk_pool,
        k=min(len(at_risk_pool), rng.randint(AT_RISK_COUNT[0], AT_RISK_COUNT[1])),
    ))

    for i, (bucket, raw_lo, raw_hi) in enumerate(bucket_pools):
        user_id = f"demo_usr_{i+1:03d}"
        category = assign_category(rng)
        is_likely = i in likely_indices
        is_at_risk = i in at_risk_indices
        plans.append({
            "user_id": user_id,
            "bucket": bucket,
            "raw_lo": raw_lo,
            "raw_hi": raw_hi,
            "category": category,
            "likely_to_attend": is_likely,
            "at_risk": is_at_risk,
        })
    return plans


def run(db_path: str, reset: bool, user_limit: Optional[int] = None) -> None:
    rng = Random(SEED)
    db_abs = os.path.abspath(db_path)
    print(f"Database: {db_abs}")
    if reset:
        print("Resetting database...")
        reset_database(db_path)

    window_start, window_end = _day_aligned_window(30)
    # At-risk: events only in first 10 days of window (21-30 days ago)
    at_risk_end = window_start + timedelta(days=10)

    plans = build_user_plan(rng)
    if user_limit:
        plans = plans[:user_limit]
    print(f"Generating events for {len(plans)} users...")

    inserted = 0
    for idx, plan in enumerate(plans):
        if (idx + 1) % 25 == 0:
            print(f"  Progress: {idx + 1}/{len(plans)} users...")
        user_id = plan["user_id"]
        raw_lo, raw_hi = plan["raw_lo"], plan["raw_hi"]
        category = plan["category"]
        likely = plan["likely_to_attend"]
        at_risk = plan["at_risk"]

        # Likely to Attend: >= 3 newsletter_click, no event_purchase
        require_nl = 3 if likely else 0
        allow_purchase = not likely

        events_spec, _ = generate_raw_score_from_events(
            raw_lo, raw_hi, rng, require_nl_clicks=require_nl, allow_purchase=allow_purchase
        )

        # Choose time range for this user
        if at_risk:
            ts_start, ts_end = window_start, at_risk_end
        else:
            ts_start, ts_end = window_start, window_end

        for event_name, _ in events_spec:
            occurred = _occurred_at_in_range(ts_start, ts_end, rng)
            cat = category if event_name in ("article_view", "newsletter_click") else None
            ev = _base_event(user_id, event_name, occurred, category=cat)
            result = ingest_event(ev, db_path=db_path)
            if result.append_status == "inserted":
                inserted += 1

    print(f"Inserted {inserted} events.")

    stats = get_dashboard_stats(db_path=db_path)
    buckets = [
        ("0-20", 0, 20),
        ("20-40", 20, 40),
        ("40-60", 40, 60),
        ("60-80", 60, 80),
        ("80-100", 80, 101),
    ]
    distribution = {b[0]: 0 for b in buckets}
    for h in stats["histogram"]:
        distribution[h["bucket"]] = h["count"]

    print("\n--- Summary ---")
    print(f"Total users: {stats['total_users']}")
    print("Score distribution:")
    for b, lo, hi in buckets:
        print(f"  {b}: {distribution[b]}")
    print(f"Likely to Attend (score>60, ≥3 nl clicks, no purchase): {len(stats.get('high_intent_no_purchase', []))}")
    # At risk count: users with score < 20 - we can't easily verify "no activity in 20 days" from stats
    at_risk = sum(1 for r in stats.get("users_below_20", []) if r["normalized_score"] < 20)
    print(f"At Risk (score < 20): {at_risk}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate demo data for Rouleur Insight Engine")
    parser.add_argument("--reset", action="store_true", help="Reset database before generating")
    parser.add_argument("--db", default=None, help=f"Database path (default: {DEFAULT_DB_PATH})")
    parser.add_argument("--users", type=int, default=None, help="Limit users (for testing)")
    args = parser.parse_args()
    db_path = args.db or os.environ.get("DATABASE_URL", DEFAULT_DB_PATH)
    run(db_path, args.reset, args.users)


if __name__ == "__main__":
    main()
