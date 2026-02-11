"""Dashboard HTML template and render logic."""

from collections import Counter
from typing import Optional

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Rouleur Insight Engine — Engagement Overview</title>
  <style>
    :root {{
      --rouleur-red: #8b1538;
      --rouleur-black: #111;
      --rouleur-text: #333;
      --rouleur-muted: #666;
      --rouleur-border: #e5e5e5;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
      margin: 0; padding: 0; background: #fff;
      color: var(--rouleur-text); line-height: 1.6;
    }}
    .hero {{
      position: relative; padding: 4rem 2rem 3rem; margin-bottom: 3rem;
      background: linear-gradient(180deg, #fafafa 0%, #fff 100%);
      border-bottom: 1px solid var(--rouleur-border);
    }}
    .hero-title {{
      font-family: Georgia, "Times New Roman", serif;
      font-size: 2.75rem; font-weight: 400; letter-spacing: -0.02em;
      color: var(--rouleur-black); margin: 0 0 0.5rem;
    }}
    .hero-subtitle {{
      font-size: 1rem; color: var(--rouleur-muted);
      max-width: 36em; letter-spacing: 0.01em;
    }}
    .main {{ max-width: 960px; margin: 0 auto; padding: 0 2rem 4rem; }}
    .section {{ margin-top: 3.5rem; }}
    .section-title {{
      font-family: Georgia, "Times New Roman", serif;
      font-size: 1.5rem; font-weight: 400; color: var(--rouleur-black);
      margin: 0 0 0.25rem; padding-bottom: 0.5rem;
      border-bottom: 2px solid var(--rouleur-red);
      letter-spacing: 0.02em;
    }}
    .section-desc {{ font-size: 0.875rem; color: var(--rouleur-muted); margin: 0.5rem 0 1.25rem; }}
    .stats {{
      display: flex; flex-wrap: wrap; gap: 2rem 3rem;
      margin: 1.5rem 0; padding: 0;
    }}
    .stat {{ min-width: 120px; }}
    .stat-value {{
      font-family: Georgia, serif; font-size: 2.25rem; font-weight: 400;
      color: var(--rouleur-black); letter-spacing: -0.02em;
    }}
    .stat-value.accent {{ color: var(--rouleur-red); }}
    .stat-label {{
      font-size: 0.75rem; color: var(--rouleur-muted);
      text-transform: uppercase; letter-spacing: 0.1em; margin-top: 0.25rem;
    }}
    .histogram {{
      display: flex; align-items: flex-end; gap: 0.75rem;
      height: 140px; margin: 2rem 0; padding: 0;
    }}
    .bar-wrap {{ flex: 1; display: flex; flex-direction: column; align-items: center; }}
    .bar {{
      width: 100%; background: var(--rouleur-red); min-height: 4px;
      transition: height 0.2s;
    }}
    .bar-label {{
      font-size: 0.7rem; color: var(--rouleur-muted);
      text-transform: uppercase; letter-spacing: 0.08em; margin-top: 0.75rem;
    }}
    .table-wrap {{ margin-top: 1rem; }}
    table {{
      width: 100%; border-collapse: collapse;
      font-size: 0.9375rem;
    }}
    th {{
      font-size: 0.7rem; font-weight: 600; color: var(--rouleur-muted);
      text-transform: uppercase; letter-spacing: 0.12em;
      padding: 0.75rem 1rem; text-align: left;
      border-bottom: 1px solid var(--rouleur-border);
      background: transparent;
    }}
    td {{
      padding: 0.875rem 1rem;
      border-bottom: 1px solid var(--rouleur-border);
    }}
    tr:last-child td {{ border-bottom: none; }}
    tr:hover td {{ background: #fafafa; }}
    .empty {{ color: var(--rouleur-muted); font-style: italic; }}
    a {{ color: var(--rouleur-black); text-decoration: none; }}
    a:hover {{ color: var(--rouleur-red); text-decoration: underline; }}
    .filter-bar {{ background: #fafafa; padding: 1.25rem 2rem; margin-bottom: 2rem; border-bottom: 1px solid var(--rouleur-border); }}
    .filter-bar form {{ display: flex; flex-wrap: wrap; gap: 1rem 1.5rem; align-items: flex-end; max-width: 960px; margin: 0 auto; }}
    .filter-group {{ display: flex; flex-direction: column; gap: 0.25rem; }}
    .filter-group label {{ font-size: 0.7rem; color: var(--rouleur-muted); text-transform: uppercase; letter-spacing: 0.08em; }}
    .filter-group input, .filter-group select {{ padding: 0.4rem 0.6rem; font-size: 0.875rem; border: 1px solid var(--rouleur-border); border-radius: 2px; }}
    .filter-actions {{ display: flex; gap: 0.5rem; align-items: center; }}
    .filter-actions button {{ padding: 0.4rem 1rem; font-size: 0.875rem; background: var(--rouleur-black); color: white; border: none; border-radius: 2px; cursor: pointer; }}
    .filter-actions a {{ font-size: 0.875rem; color: var(--rouleur-muted); }}
  </style>
</head>
<body>
  {filter_bar}
  <header class="hero">
    <h1 class="hero-title">Engagement Overview</h1>
    <p class="hero-subtitle">Understanding reader behaviour beyond open rates.</p>
  </header>

  <main class="main">
    <section class="section">
      <h2 class="section-title">Executive Insight</h2>
      <div class="stats">
        <div class="stat"><span class="stat-value accent">{pct_above_60}%</span><div class="stat-label">Highly Engaged (&gt;60)</div></div>
        <div class="stat"><span class="stat-value accent">{likely_to_attend_count}</span><div class="stat-label">Likely to Attend an Event</div></div>
        <div class="stat"><span class="stat-value">{most_dominant_category}</span><div class="stat-label">Most Dominant Category</div></div>
      </div>
    </section>

    <section class="section">
      <h2 class="section-title">Summary</h2>
      <div class="stats">
        <div class="stat"><span class="stat-value">{total_users}</span><div class="stat-label">Users with scores</div></div>
        <div class="stat"><span class="stat-value">{avg_score}</span><div class="stat-label">Average score</div></div>
        <div class="stat"><span class="stat-value">{pct_above_60}%</span><div class="stat-label">Score &gt; 60</div></div>
        <div class="stat"><span class="stat-value">{pct_below_20}%</span><div class="stat-label">Score &lt; 20</div></div>
      </div>
    </section>

    <section class="section">
      <h2 class="section-title">Score Distribution</h2>
      <div class="histogram">
        {histogram_bars}
      </div>
    </section>

    <section class="section" id="graphisme">
      <div id="graphisme-root"></div>
      <script type="module" src="/static/graphisme.js"></script>
    </section>

    <section class="section">
      <h2 class="section-title">Top 10 Users by Score</h2>
      <div class="table-wrap">{top_10_table}</div>
    </section>

    <section class="section">
      <h2 class="section-title">Likely to Attend an Event</h2>
      <p class="section-desc">Score &gt; 60, newsletter clicks ≥ 3, no event purchases (last 30 days)</p>
      <div class="table-wrap">{high_intent_table}</div>
    </section>

    <section class="section">
      <h2 class="section-title">At Risk – Needs Reactivation</h2>
      <div class="table-wrap">{users_below_20_table}</div>
    </section>
  </main>
</body>
</html>
"""


def _recommended_action(score: float) -> str:
    if score > 80:
        return "VIP / Early Access Invite"
    if score >= 60:
        return "Promote Next Event"
    if score >= 40:
        return "Send Featured Content"
    if score >= 20:
        return "Nurture Campaign"
    return "Reactivation Campaign"


FILTER_BAR_HTML = """<div class="filter-bar">
  <form method="get" action="/internal/dashboard">
    <div class="filter-group">
      <label>Min Score</label>
      <input type="number" name="min_score" min="0" max="100" placeholder="0" value="{min_score}">
    </div>
    <div class="filter-group">
      <label>Max Score</label>
      <input type="number" name="max_score" min="0" max="100" placeholder="100" value="{max_score}">
    </div>
    <div class="filter-group">
      <label>Primary Interest</label>
      <select name="category" style="min-width:120px;">
        <option value="">All</option>
        <option value="gravel"{cat_gravel}>gravel</option>
        <option value="culture"{cat_culture}>culture</option>
        <option value="events"{cat_events}>events</option>
        <option value="pro_racing"{cat_pro}>pro_racing</option>
        <option value="long_read"{cat_long}>long_read</option>
        <option value="interviews"{cat_interviews}>interviews</option>
      </select>
    </div>
    <div class="filter-group">
      <label>Segment</label>
      <select name="segment">
        <option value="">All</option>
        <option value="vip"{seg_vip}>VIP (&gt;80)</option>
        <option value="highly_engaged"{seg_he}>Highly Engaged (&gt;60)</option>
        <option value="likely_to_attend"{seg_lt}>Likely to Attend</option>
        <option value="nurture"{seg_nurture}>Nurture (20–60)</option>
        <option value="at_risk"{seg_at}>At Risk (&lt;20)</option>
      </select>
    </div>
    <div class="filter-group">
      <label>Activity</label>
      <select name="activity_recency">
        <option value="">All</option>
        <option value="7"{act_7}>Last 7 days</option>
        <option value="14"{act_14}>Last 14 days</option>
        <option value="30"{act_30}>Last 30 days</option>
        <option value="no_activity_20"{act_na}>No activity 20+ days</option>
      </select>
    </div>
    <div class="filter-group">
      <label>Event Purchase</label>
      <select name="event_purchase">
        <option value="">All</option>
        <option value="no"{ep_no}>No purchase</option>
        <option value="yes"{ep_yes}>Purchased</option>
      </select>
    </div>
    <div class="filter-group">
      <label>Newsletter Clicks</label>
      <select name="newsletter_clicks">
        <option value="">All</option>
        <option value="1"{nc_1}>≥ 1</option>
        <option value="3"{nc_3}>≥ 3</option>
        <option value="5"{nc_5}>≥ 5</option>
      </select>
    </div>
    <div class="filter-actions">
      <button type="submit">Apply</button>
      <a href="/internal/dashboard">Clear</a>
    </div>
  </form>
</div>"""


def render_dashboard(stats: dict, filter_params: Optional[dict] = None) -> str:
    max_count = max((h["count"] for h in stats["histogram"]), default=1)
    bars = []
    for h in stats["histogram"]:
        pct = 100 * h["count"] / max_count if max_count else 0
        bars.append(
            f'<div class="bar-wrap">'
            f'<div class="bar" style="height:{max(4, pct)}%"></div>'
            f'<span class="bar-label">{h["bucket"]}<br>({h["count"]})</span>'
            f'</div>'
        )
    histogram_html = "\n".join(bars)

    top_10 = stats["top_10"]
    high_intent = stats.get("high_intent_no_purchase", [])

    def top_10_rows(data):
        if not data:
            return '<tr><td colspan="4" class="empty">No users</td></tr>'
        return "".join(
            f'<tr><td><a href="/internal/users/{r["user_id"]}/profile">{r["user_id"]}</a></td><td>{r["normalized_score"]}</td>'
            f'<td>{r.get("main_category") or "—"}</td><td>{_recommended_action(r["normalized_score"])}</td></tr>'
            for r in data
        )

    def high_intent_rows(data):
        if not data:
            return '<tr><td colspan="3" class="empty">No users</td></tr>'
        return "".join(
            f'<tr><td><a href="/internal/users/{r["user_id"]}/profile">{r["user_id"]}</a></td><td>{r["normalized_score"]}</td><td>{_recommended_action(r["normalized_score"])}</td></tr>'
            for r in data
        )

    def below_20_rows(data):
        if not data:
            return '<tr><td colspan="3" class="empty">No users</td></tr>'
        return "".join(
            f'<tr><td><a href="/internal/users/{r["user_id"]}/profile">{r["user_id"]}</a></td><td>{r["normalized_score"]}</td><td>{_recommended_action(r["normalized_score"])}</td></tr>'
            for r in data
        )

    categories = [r.get("main_category") for r in top_10 if r.get("main_category")]
    most_dominant = Counter(categories).most_common(1)[0][0] if categories else "—"

    fp = filter_params if filter_params is not None else {}
    def _sel(name, val):
        v = fp.get(name) if hasattr(fp, "get") else ""
        return " selected" if str(v) == str(val) else ""
    filter_bar = FILTER_BAR_HTML.format(
        min_score=fp.get("min_score", "") if hasattr(fp, "get") else "",
        max_score=fp.get("max_score", "") if hasattr(fp, "get") else "",
        cat_gravel=_sel("category", "gravel"), cat_culture=_sel("category", "culture"),
        cat_events=_sel("category", "events"), cat_pro=_sel("category", "pro_racing"),
        cat_long=_sel("category", "long_read"), cat_interviews=_sel("category", "interviews"),
        seg_vip=_sel("segment", "vip"), seg_he=_sel("segment", "highly_engaged"),
        seg_lt=_sel("segment", "likely_to_attend"), seg_nurture=_sel("segment", "nurture"),
        seg_at=_sel("segment", "at_risk"),
        act_7=_sel("activity_recency", "7"), act_14=_sel("activity_recency", "14"),
        act_30=_sel("activity_recency", "30"), act_na=_sel("activity_recency", "no_activity_20"),
        ep_no=_sel("event_purchase", "no"), ep_yes=_sel("event_purchase", "yes"),
        nc_1=_sel("newsletter_clicks", "1"), nc_3=_sel("newsletter_clicks", "3"),
        nc_5=_sel("newsletter_clicks", "5"),
    )

    top_10_html = (
        "<table><thead><tr><th>User ID</th><th>Engagement Score</th><th>Primary Interest</th><th>Recommended Action</th></tr></thead>"
        f"<tbody>{top_10_rows(top_10)}</tbody></table>"
    )
    high_intent_html = (
        "<table><thead><tr><th>User ID</th><th>Engagement Score</th><th>Recommended Action</th></tr></thead>"
        f"<tbody>{high_intent_rows(high_intent)}</tbody></table>"
    )
    below_20_html = (
        "<table><thead><tr><th>User ID</th><th>Engagement Score</th><th>Recommended Action</th></tr></thead>"
        f"<tbody>{below_20_rows(stats['users_below_20'])}</tbody></table>"
    )

    return DASHBOARD_HTML.format(
        filter_bar=filter_bar,
        total_users=stats["total_users"],
        avg_score=stats["avg_score"],
        pct_above_60=stats["pct_above_60"],
        pct_below_20=stats["pct_below_20"],
        likely_to_attend_count=len(high_intent),
        most_dominant_category=most_dominant,
        histogram_bars=histogram_html,
        top_10_table=top_10_html,
        high_intent_table=high_intent_html,
        users_below_20_table=below_20_html,
    )
