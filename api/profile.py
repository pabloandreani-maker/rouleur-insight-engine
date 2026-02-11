"""User profile page template and render logic."""

PROFILE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>User Profile — {user_id}</title>
  <style>
    :root {{ --rouleur-red: #8b1538; --rouleur-black: #111; --rouleur-text: #333; --rouleur-muted: #666; --rouleur-border: #e5e5e5; }}
    * {{ box-sizing: border-box; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif; margin: 0; padding: 0; background: #fff; color: var(--rouleur-text); line-height: 1.6; }}
    .hero {{ padding: 3rem 2rem 2rem; margin-bottom: 2rem; background: linear-gradient(180deg, #fafafa 0%, #fff 100%); border-bottom: 1px solid var(--rouleur-border); }}
    .hero-title {{ font-family: Georgia, serif; font-size: 2rem; font-weight: 400; color: var(--rouleur-black); margin: 0 0 0.25rem; }}
    .back-link {{ font-size: 0.875rem; color: var(--rouleur-muted); text-decoration: none; margin-bottom: 1rem; display: inline-block; }}
    .back-link:hover {{ color: var(--rouleur-red); }}
    .main {{ max-width: 720px; margin: 0 auto; padding: 0 2rem 4rem; }}
    .section {{ margin-top: 2.5rem; }}
    .section-title {{ font-family: Georgia, serif; font-size: 1.25rem; font-weight: 400; color: var(--rouleur-black); margin: 0 0 1rem; padding-bottom: 0.4rem; border-bottom: 2px solid var(--rouleur-red); }}
    .overview-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 1rem 2rem; }}
    .overview-item {{ }}
    .overview-label {{ font-size: 0.7rem; color: var(--rouleur-muted); text-transform: uppercase; letter-spacing: 0.1em; }}
    .overview-value {{ font-size: 1rem; margin-top: 0.15rem; }}
    .overview-value.score {{ font-family: Georgia, serif; font-size: 1.5rem; color: var(--rouleur-red); }}
    .timeline-list {{ list-style: none; padding: 0; margin: 0; }}
    .timeline-item {{ padding: 0.75rem 0; border-bottom: 1px solid var(--rouleur-border); display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; }}
    .timeline-item:last-child {{ border-bottom: none; }}
    .timeline-name {{ font-weight: 500; }}
    .timeline-date {{ font-size: 0.85rem; color: var(--rouleur-muted); }}
    .timeline-cat {{ font-size: 0.8rem; color: var(--rouleur-muted); text-transform: capitalize; }}
    .breakdown {{ background: #fafafa; padding: 1rem 1.25rem; border-radius: 2px; }}
    .breakdown-line {{ margin: 0.25rem 0; font-size: 0.9rem; }}
    .crm-placeholder {{ background: #fafafa; padding: 1rem 1.25rem; border-radius: 2px; color: var(--rouleur-muted); font-size: 0.9rem; }}
    .crm-row {{ margin: 0.35rem 0; }}
  </style>
</head>
<body>
  <header class="hero">
    <a href="/internal/dashboard" class="back-link">← Back to Dashboard</a>
    <h1 class="hero-title">{user_id}</h1>
    <p style="color:var(--rouleur-muted);margin:0;font-size:0.9rem;">Engagement Profile</p>
  </header>

  <main class="main">
    <section class="section">
      <h2 class="section-title">User Overview</h2>
      <div class="overview-grid">
        <div class="overview-item"><div class="overview-label">User ID</div><div class="overview-value">{user_id}</div></div>
        <div class="overview-item"><div class="overview-label">Engagement Score</div><div class="overview-value score">{normalized_score}</div></div>
        <div class="overview-item"><div class="overview-label">Raw Score</div><div class="overview-value">{raw_score}</div></div>
        <div class="overview-item"><div class="overview-label">Primary Interest</div><div class="overview-value">{primary_interest}</div></div>
        <div class="overview-item"><div class="overview-label">Last Activity</div><div class="overview-value">{last_activity}</div></div>
        <div class="overview-item"><div class="overview-label">Total Events (30d)</div><div class="overview-value">{total_events}</div></div>
        <div class="overview-item"><div class="overview-label">Newsletter Clicks</div><div class="overview-value">{newsletter_clicks}</div></div>
        <div class="overview-item"><div class="overview-label">Article Views</div><div class="overview-value">{article_views}</div></div>
        <div class="overview-item"><div class="overview-label">Event Purchases</div><div class="overview-value">{event_purchases}</div></div>
        <div class="overview-item"><div class="overview-label">Engagement Segment</div><div class="overview-value">{engagement_segment}</div></div>
      </div>
    </section>

    <section class="section">
      <h2 class="section-title">Behaviour Timeline</h2>
      <p style="font-size:0.875rem;color:var(--rouleur-muted);margin:0 0 1rem;">Chronological events (last 30 days)</p>
      {timeline_html}
    </section>

    <section class="section">
      <h2 class="section-title">Engagement Breakdown</h2>
      <div class="breakdown">
        <div class="breakdown-line">Article views × 1 = {article_weight} pts</div>
        <div class="breakdown-line">Newsletter clicks × 2 = {newsletter_weight} pts</div>
        <div class="breakdown-line" style="margin-top:0.75rem;font-weight:500;">Raw score = {raw_score} → Normalized (0–100) = {normalized_score}</div>
      </div>
    </section>

    <section class="section">
      <h2 class="section-title">CRM Data (if available)</h2>
      <div class="crm-placeholder">
        <div class="crm-row"><strong>Email:</strong> —</div>
        <div class="crm-row"><strong>Subscription Status:</strong> —</div>
        <div class="crm-row"><strong>Subscription Type:</strong> —</div>
        <div class="crm-row"><strong>Country:</strong> —</div>
        <div class="crm-row"><strong>Last Campaign Opened:</strong> —</div>
      </div>
    </section>
  </main>
</body>
</html>
"""


def _format_occurred_at(s: str) -> str:
    """Format ISO date for display."""
    if not s:
        return "—"
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y, %H:%M")
    except (ValueError, TypeError):
        return s


def render_profile(profile: dict) -> str:
    events = profile.get("events", [])
    if not events:
        timeline_html = '<p style="color:var(--rouleur-muted);font-style:italic;">No events in the last 30 days.</p>'
    else:
        items = []
        for e in events:
            name = e.get("event_name", "—")
            occurred = _format_occurred_at(e.get("occurred_at", ""))
            cat = e.get("category") or ""
            cat_html = f'<span class="timeline-cat">{cat}</span>' if cat else ""
            items.append(f'<li class="timeline-item"><span class="timeline-name">{name}</span><span class="timeline-date">{occurred}</span>{cat_html}</li>')
        timeline_html = f'<ul class="timeline-list">{"".join(items)}</ul>'

    last_activity = profile.get("last_activity") or "—"
    if last_activity != "—":
        last_activity = _format_occurred_at(last_activity)

    return PROFILE_HTML.format(
        user_id=profile["user_id"],
        normalized_score=profile["normalized_score"],
        raw_score=profile["raw_score"],
        primary_interest=profile["primary_interest"],
        last_activity=last_activity,
        total_events=profile["total_events"],
        newsletter_clicks=profile["newsletter_clicks"],
        article_views=profile["article_views"],
        event_purchases=profile["event_purchases"],
        engagement_segment=profile["engagement_segment"],
        timeline_html=timeline_html,
        article_weight=profile["article_weight"],
        newsletter_weight=profile["newsletter_weight"],
    )
