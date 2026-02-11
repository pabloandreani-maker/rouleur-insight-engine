"""Score store. Persists user scores and audit records."""

import json
import os
import sqlite3
from collections import Counter
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple, Any, List

from event.store import _get_connection, init_schema

KNOWN_CATEGORIES = frozenset({"gravel", "pro_racing", "culture", "events", "long_read", "interviews"})


def _day_aligned_window(days: int = 30) -> tuple:
    """Day-aligned 30-day window. Returns (window_start, window_end) as ISO 8601 UTC strings."""
    now = datetime.now(timezone.utc)
    window_end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    window_start = window_end - timedelta(days=days)
    return (
        window_start.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        window_end.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
    )


def _dominant_category(categories: List[str]) -> Optional[str]:
    """Return most frequent category, or None if none valid."""
    valid = [c for c in categories if c in KNOWN_CATEGORIES]
    if not valid:
        return None
    return Counter(valid).most_common(1)[0][0]


def _fetch_events_for_users(
    conn: sqlite3.Connection,
    user_ids: List[str],
    window_start: str,
    window_end: str,
) -> dict:
    """Fetch events for given users in window. Returns {user_id: [event_dict, ...]}."""
    if not user_ids:
        return {}
    placeholders = ",".join("?" * len(user_ids))
    rows = conn.execute(
        """SELECT user_id, event_name, raw_payload FROM events
           WHERE user_id IN ({}) AND occurred_at >= ? AND occurred_at < ?
           ORDER BY occurred_at""".format(placeholders),
        (*user_ids, window_start, window_end),
    ).fetchall()
    out = {}
    for row in rows:
        uid = row["user_id"]
        if uid not in out:
            out[uid] = []
        try:
            ev = json.loads(row["raw_payload"])
        except (json.JSONDecodeError, TypeError):
            ev = {"event_name": row["event_name"]}
        out[uid].append(ev)
    return out

def _resolve_db_path() -> str:
    p = os.environ.get("DATABASE_URL", "rouleur.db")
    return os.path.abspath(p) if not os.path.isabs(p) else p
DEFAULT_DB_PATH = _resolve_db_path()
NORMALIZATION_VERSION = "v1"

# V1 Audit rule: audit written only when normalized_score changes.
# raw_score-only changes (e.g. config change with same normalized) are NOT audited in V1.


def _utc_now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def get_latest_score(
    user_id: str,
    db_path: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[Tuple[float, ...]]:
    """Returns (normalized_score, raw_score, computed_at) or None."""
    if conn is not None:
        row = conn.execute(
            "SELECT normalized_score, raw_score, computed_at FROM user_scores WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            return None
        return (row["normalized_score"], row["raw_score"], row["computed_at"])

    path = db_path or DEFAULT_DB_PATH
    conn = _get_connection(path)
    try:
        init_schema(conn)
        row = conn.execute(
            "SELECT normalized_score, raw_score, computed_at FROM user_scores WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            return None
        return (row["normalized_score"], row["raw_score"], row["computed_at"])
    finally:
        conn.close()


def save_score(
    user_id: str,
    normalized_score: float,
    raw_score: float,
    raw_min: float,
    raw_max: float,
    contributing_event_ids: list,
    previous_normalized: Optional[float],
    trigger_reason: str,
    db_path: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> None:
    """
    Upsert user_scores. Write audit record only when normalized_score changes.

    V1 Audit rule: audit written only when normalized_score changes.
    raw_score-only changes are NOT audited in V1.
    """
    now = _utc_now_iso()
    contrib_json = json.dumps(contributing_event_ids)

    def _do_save(c: sqlite3.Connection) -> None:
        c.execute(
            """INSERT INTO user_scores (
                user_id, normalized_score, raw_score, computed_at,
                raw_min, raw_max, normalization_version
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                normalized_score = excluded.normalized_score,
                raw_score = excluded.raw_score,
                computed_at = excluded.computed_at,
                raw_min = excluded.raw_min,
                raw_max = excluded.raw_max,
                normalization_version = excluded.normalization_version""",
            (user_id, normalized_score, raw_score, now, raw_min, raw_max, NORMALIZATION_VERSION),
        )
        if previous_normalized is None or previous_normalized != normalized_score:
            c.execute(
                """INSERT INTO score_audit (
                    user_id, previous_score, new_score, raw_score,
                    raw_min, raw_max, normalization_version,
                    contributing_event_ids, recalculation_timestamp, trigger_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    user_id,
                    previous_normalized,
                    normalized_score,
                    raw_score,
                    raw_min,
                    raw_max,
                    NORMALIZATION_VERSION,
                    contrib_json,
                    now,
                    trigger_reason,
                ),
            )

    if conn is not None:
        _do_save(conn)
        return

    path = db_path or DEFAULT_DB_PATH
    conn = _get_connection(path)
    try:
        init_schema(conn)
        conn.execute("BEGIN IMMEDIATE")
        try:
            _do_save(conn)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    finally:
        conn.close()


def _apply_filters(
    conn: sqlite3.Connection,
    window_start: str,
    window_end: str,
    filters: Any,
) -> Optional[set]:
    """
    Return set of user_ids matching all filters, or None if no filters.
    """
    if not filters or (hasattr(filters, "keys") and len(list(filters.keys())) == 0):
        return None

    # Build per-user attributes for all scored users
    rows = conn.execute(
        "SELECT user_id, normalized_score, raw_score FROM user_scores"
    ).fetchall()
    if not rows:
        return set()

    all_user_ids = [r["user_id"] for r in rows]
    user_events = _fetch_events_for_users(conn, all_user_ids, window_start, window_end)
    scores = {r["user_id"]: r["normalized_score"] for r in rows}

    # Per-user computed fields
    def nl_clicks(uid):
        return sum(1 for e in user_events.get(uid, []) if e.get("event_name") == "newsletter_click")

    def has_purchase(uid):
        return any(e.get("event_name") == "event_purchase" for e in user_events.get(uid, []))

    def last_activity(uid):
        evs = user_events.get(uid, [])
        if not evs:
            return None
        return max(e.get("occurred_at") or "" for e in evs)

    def dominant_cat(uid):
        cats = [e.get("category") for e in user_events.get(uid, []) if e.get("category")]
        return _dominant_category(cats)

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)

    def parse_dt(s):
        if not s:
            return None
        try:
            from datetime import datetime
            return datetime.fromisoformat(s.replace("Z", "+00:00"))
        except (ValueError, TypeError):
            return None

    def days_ago(dt_str):
        dt = parse_dt(dt_str)
        if dt is None:
            return 999
        delta = now - dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else now - dt
        return delta.days

    allowed = set(all_user_ids)

    # min_score, max_score
    if filters.get("min_score"):
        try:
            mn = float(filters["min_score"])
            allowed &= {u for u in allowed if scores.get(u, 0) >= mn}
        except (ValueError, TypeError):
            pass
    if filters.get("max_score"):
        try:
            mx = float(filters["max_score"])
            allowed &= {u for u in allowed if scores.get(u, 0) <= mx}
        except (ValueError, TypeError):
            pass

    # category (multi: category=gravel&category=culture)
    cats = filters.getlist("category") if hasattr(filters, "getlist") else []
    if not cats and filters.get("category"):
        v = filters.get("category")
        cats = [v] if isinstance(v, str) else list(v) if v else []
    if cats:
        valid_cats = set(c.strip().lower() for c in cats if c and c.strip() in KNOWN_CATEGORIES)
        if valid_cats:
            allowed &= {u for u in allowed if dominant_cat(u) in valid_cats}

    # segment
    seg = (filters.get("segment") or "").strip().lower()
    if seg:
        if seg == "vip":
            allowed &= {u for u in allowed if scores.get(u, 0) > 80}
        elif seg == "highly_engaged" or seg == "highly engaged":
            allowed &= {u for u in allowed if scores.get(u, 0) > 60}
        elif seg == "likely_to_attend" or seg == "likely to attend":
            allowed &= {
                u for u in allowed
                if scores.get(u, 0) > 60 and nl_clicks(u) >= 3 and not has_purchase(u)
            }
        elif seg == "nurture":
            allowed &= {u for u in allowed if 20 <= scores.get(u, 0) <= 60}
        elif seg == "at_risk" or seg == "at risk":
            allowed &= {u for u in allowed if scores.get(u, 0) < 20}

    # activity_recency
    rec = (filters.get("activity_recency") or "").strip().lower()
    if rec:
        if rec == "7" or rec == "last_7":
            allowed &= {u for u in allowed if days_ago(last_activity(u)) <= 7}
        elif rec == "14" or rec == "last_14":
            allowed &= {u for u in allowed if days_ago(last_activity(u)) <= 14}
        elif rec == "30" or rec == "last_30":
            allowed &= {u for u in allowed if days_ago(last_activity(u)) <= 30}
        elif rec == "no_activity_20" or rec == "no activity 20":
            allowed &= {u for u in allowed if days_ago(last_activity(u)) >= 20}

    # event_purchase
    ep = (filters.get("event_purchase") or "").strip().lower()
    if ep == "yes" or ep == "purchased":
        allowed &= {u for u in allowed if has_purchase(u)}
    elif ep == "no" or ep == "no_purchase":
        allowed &= {u for u in allowed if not has_purchase(u)}

    # newsletter_clicks
    nc = (filters.get("newsletter_clicks") or "").strip()
    if nc:
        try:
            n = int(nc)
            allowed &= {u for u in allowed if nl_clicks(u) >= n}
        except (ValueError, TypeError):
            if nc in ("1", "3", "5"):
                allowed &= {u for u in allowed if nl_clicks(u) >= int(nc)}

    return allowed


def get_dashboard_stats(db_path: Optional[str] = None, filters: Optional[dict] = None) -> dict:
    """
    Returns dashboard stats from user_scores:
    - total_users, avg_score, pct_above_60, pct_below_20
    - histogram: list of {bucket, count} for 0-20, 20-40, 40-60, 60-80, 80-100
    - top_10: list of {user_id, normalized_score, raw_score}
    - users_below_20: list of {user_id, normalized_score, raw_score}
    """
    path = db_path or DEFAULT_DB_PATH
    conn = _get_connection(path)
    try:
        init_schema(conn)

        window_start, window_end = _day_aligned_window(30)
        filtered_ids = _apply_filters(conn, window_start, window_end, filters or {})

        total = conn.execute(
            "SELECT COUNT(*) as n FROM user_scores"
        ).fetchone()["n"]
        if total == 0:
            return {
                "total_users": 0,
                "avg_score": 0.0,
                "pct_above_60": 0.0,
                "pct_below_20": 0.0,
                "histogram": [
                    {"bucket": "0-20", "count": 0},
                    {"bucket": "20-40", "count": 0},
                    {"bucket": "40-60", "count": 0},
                    {"bucket": "60-80", "count": 0},
                    {"bucket": "80-100", "count": 0},
                ],
                "top_10": [],
                "users_below_20": [],
                "high_intent_no_purchase": [],
            }

        if filtered_ids is not None:
            if not filtered_ids:
                return {
                    "total_users": 0,
                    "avg_score": 0.0,
                    "pct_above_60": 0.0,
                    "pct_below_20": 0.0,
                    "histogram": [
                        {"bucket": "0-20", "count": 0},
                        {"bucket": "20-40", "count": 0},
                        {"bucket": "40-60", "count": 0},
                        {"bucket": "60-80", "count": 0},
                        {"bucket": "80-100", "count": 0},
                    ],
                    "top_10": [],
                    "users_below_20": [],
                    "high_intent_no_purchase": [],
                }
            ph = ",".join("?" * len(filtered_ids))
            args = tuple(filtered_ids)
            base_sql = f"SELECT * FROM user_scores WHERE user_id IN ({ph})"
            total = len(filtered_ids)
        else:
            base_sql = "SELECT * FROM user_scores"
            args = ()
            total = conn.execute("SELECT COUNT(*) as n FROM user_scores").fetchone()["n"]

        rows_all = conn.execute(base_sql, args).fetchall()
        scores_list = [{"user_id": r["user_id"], "normalized_score": r["normalized_score"], "raw_score": r["raw_score"]} for r in rows_all]

        avg = sum(r["normalized_score"] for r in scores_list) / len(scores_list) if scores_list else 0.0
        above_60 = sum(1 for r in scores_list if r["normalized_score"] > 60)
        below_20 = sum(1 for r in scores_list if r["normalized_score"] < 20)

        def bucket_count(lo, hi):
            return sum(1 for r in scores_list if lo <= r["normalized_score"] < hi)
        histogram = [
            {"bucket": "0-20", "count": bucket_count(0, 20)},
            {"bucket": "20-40", "count": bucket_count(20, 40)},
            {"bucket": "40-60", "count": bucket_count(40, 60)},
            {"bucket": "60-80", "count": bucket_count(60, 80)},
            {"bucket": "80-100", "count": bucket_count(80, 101)},
        ]

        sorted_by_score = sorted(scores_list, key=lambda x: -x["normalized_score"])
        top_10_rows = sorted_by_score[:10]
        top_10_user_ids = [r["user_id"] for r in top_10_rows]
        high_intent_candidates = [r for r in sorted_by_score if r["normalized_score"] > 60]
        high_intent_user_ids = [r["user_id"] for r in high_intent_candidates]
        all_user_ids = list(dict.fromkeys(top_10_user_ids + high_intent_user_ids))
        user_events = _fetch_events_for_users(conn, all_user_ids, window_start, window_end)

        top_10 = []
        for r in top_10_rows:
            uid = r["user_id"]
            events = user_events.get(uid, [])
            categories = [e.get("category") for e in events if e.get("category")]
            main_cat = _dominant_category(categories)
            top_10.append({
                "user_id": uid,
                "normalized_score": r["normalized_score"],
                "raw_score": r["raw_score"],
                "main_category": main_cat,
            })

        high_intent_no_purchase = []
        high_intent_by_user = {r["user_id"]: r for r in high_intent_candidates}
        for uid in high_intent_user_ids:
            events = user_events.get(uid, [])
            nl_clicks = sum(1 for e in events if e.get("event_name") == "newsletter_click")
            has_purchase = any(e.get("event_name") == "event_purchase" for e in events)
            if nl_clicks >= 3 and not has_purchase:
                r = high_intent_by_user[uid]
                high_intent_no_purchase.append({
                    "user_id": uid,
                    "normalized_score": r["normalized_score"],
                    "raw_score": r["raw_score"],
                })
        high_intent_no_purchase = sorted(
            high_intent_no_purchase, key=lambda x: -x["normalized_score"]
        )[:10]

        below_20_rows = sorted([r for r in scores_list if r["normalized_score"] < 20], key=lambda x: x["normalized_score"])
        users_below_20 = [
            {"user_id": r["user_id"], "normalized_score": r["normalized_score"], "raw_score": r["raw_score"]}
            for r in below_20_rows
        ]

        return {
            "total_users": total,
            "avg_score": round(float(avg), 2),
            "pct_above_60": round(100.0 * above_60 / total, 1),
            "pct_below_20": round(100.0 * below_20 / total, 1),
            "histogram": histogram,
            "top_10": top_10,
            "users_below_20": users_below_20,
            "high_intent_no_purchase": high_intent_no_purchase,
        }
    finally:
        conn.close()


def _engagement_segment(
    normalized_score: float,
    nl_clicks: int,
    has_purchase: bool,
) -> str:
    """Return engagement segment label."""
    if normalized_score > 80:
        return "VIP"
    if normalized_score > 60 and nl_clicks >= 3 and not has_purchase:
        return "Likely to Attend"
    if normalized_score > 60:
        return "Highly Engaged"
    if normalized_score >= 20:
        return "Nurture"
    return "At Risk"


def get_user_profile(user_id: str, db_path: Optional[str] = None) -> Optional[dict]:
    """
    Returns profile data for a user or None if no score exists.
    Uses 30-day window. Includes events, counts, segment.
    """
    from event.store import get_events_for_user

    score = get_latest_score(user_id, db_path=db_path)
    if score is None:
        return None

    normalized_score, raw_score, _ = score
    window_start, window_end = _day_aligned_window(30)
    events = get_events_for_user(user_id, window_start, window_end, db_path)

    article_views = sum(1 for e in events if e.get("event_name") == "article_view")
    nl_clicks = sum(1 for e in events if e.get("event_name") == "newsletter_click")
    purchases = sum(1 for e in events if e.get("event_name") == "event_purchase")

    categories = [e.get("category") for e in events if e.get("category")]
    primary_interest = _dominant_category(categories)

    last_activity = None
    if events:
        last_activity = max(e.get("occurred_at") or "" for e in events)

    article_weight = article_views * 1
    newsletter_weight = nl_clicks * 2

    segment = _engagement_segment(normalized_score, nl_clicks, purchases > 0)

    return {
        "user_id": user_id,
        "normalized_score": round(float(normalized_score), 1),
        "raw_score": round(float(raw_score), 1),
        "primary_interest": primary_interest or "—",
        "last_activity": last_activity,
        "total_events": len(events),
        "newsletter_clicks": nl_clicks,
        "article_views": article_views,
        "event_purchases": purchases,
        "engagement_segment": segment,
        "events": events,
        "article_weight": article_weight,
        "newsletter_weight": newsletter_weight,
    }
