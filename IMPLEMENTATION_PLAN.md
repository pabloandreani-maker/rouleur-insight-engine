# Rouleur Insight Engine — Implementation Plan

Execution governance: incremental delivery, vertical slices, strict separation of concerns.

---

# 1. Implementation Plan (Phases)

## Phase 0: Repo + Runtime Skeleton + Dev Scripts

| Attribute | Content |
|-----------|---------|
| **Objective** | Establish project structure, runtime environment, and developer workflow. |
| **Deliverables** | Project scaffold, dependency manifest, dev/run scripts, README, basic config. |
| **Acceptance Criteria** | • `./scripts/dev` or equivalent starts local env<br>• Dependencies install cleanly<br>• No runtime errors on empty startup<br>• README documents how to run |
| **Risks & Mitigations** | **Risk:** Wrong stack choice blocks scaling.<br>**Mitigation:** Use stack aligned with ARCHITECTURE.md (e.g. Node/Python + PostgreSQL); avoid vendor lock-in. |

---

## Phase 1: Data Model + Event Taxonomy + Validation

| Attribute | Content |
|-----------|---------|
| **Objective** | Define canonical data model, event schema, and validation rules. |
| **Deliverables** | Schema definitions (DB migrations or equivalent), EventSchema registry, Event Validator module. |
| **Acceptance Criteria** | • Event schema supports required fields per Event Contract (V1)<br>• Validator rejects invalid payloads with clear error codes (INVALID_SCHEMA, MISSING_FIELD, etc.)<br>• Both V1 event types (`article_view`, `newsletter_click`) fully defined and validated<br>• Event versioning rule enforced (see § Event Contract) |
| **Risks & Mitigations** | **Risk:** Schema too rigid blocks future event types.<br>**Mitigation:** Versioned schemas; optional fields; validation via registry. |

---

## Phase 2: Event Ingestion Pipeline (Idempotent + Dedupe + Storage)

| Attribute | Content |
|-----------|---------|
| **Objective** | Ingest events end-to-end with idempotency, deduplication, and append-only storage. |
| **Deliverables** | Event Ingest API/handler, Deduplication Service, Event Store (append-only), integration with Validator. |
| **Acceptance Criteria** | • Primary dedup key = `event_id`; exact duplicate → no-op, 200; same event_id + different payload → 409 CONFLICT<br>• No duplicate rows in Event Store under any condition<br>• Events persisted in append-only manner; no updates or deletes<br>• Structured logs for each ingest: success (event_id, user_id, event_name) or fail (reason, error_code)<br>• Soft dedup (e.g. idempotency_key): not in V1 |
| **Risks & Mitigations** | **Risk:** Dedup window too short causes duplicates.<br>**Mitigation:** V1 uses event_id only; no TTL. Future: optional idempotency_key with configurable TTL. |

---

## Phase 3: Scoring Engine (Deterministic + Replay)

| Attribute | Content |
|-----------|---------|
| **Objective** | Compute engagement scores deterministically; support full replay from event history. |
| **Deliverables** | Score Calculator, Score Normalizer (0–100), Score Store, replay mechanism. |
| **Acceptance Criteria** | • Same event set + same rule version ⇒ identical raw and normalized score<br>• Full recompute from event log produces same result as incremental; no divergence<br>• Every score change produces audit record per Audit Record Schema (user_id, previous_score, new_score, contributing_event_ids, recalculation_timestamp, trigger_reason)<br>• Normalized score always in 0–100 range; formula and normalization defined (see § Scoring Model V1)<br>• Recalc triggered on every successful event ingestion (V1)<br>• GET `/internal/users/:id/timeline` returns events list for verification |
| **Risks & Mitigations** | **Risk:** Timezone/non-determinism in score logic.<br>**Mitigation:** UTC only; no random/clock in calc; unit tests with fixed inputs. |

---

## Phase 4: Segmentation + Churn / High-Value Detection

| Attribute | Content |
|-----------|---------|
| **Objective** | Assign segments from scores; detect churn risk and high-value users. |
| **Deliverables** | Segment Engine, Segment Store, Churn Detector, High-Value Detector, State Machine (basic). |
| **Acceptance Criteria** | • Segment assignment driven by configurable rules and latest score<br>• Churn and high-value state transitions logged<br>• No direct mutation of Event or Score stores from these modules |
| **Risks & Mitigations** | **Risk:** Segment rules conflict or overlap.<br>**Mitigation:** Priority order; first match wins; tests for edge cases. |

---

## Phase 5: Analytics Queries + Minimal Internal Dashboard

| Attribute | Content |
|-----------|---------|
| **Objective** | Expose analytics queries and a minimal internal dashboard. |
| **Deliverables** | Analytics query layer (aggregations), minimal dashboard page or API. |
| **Acceptance Criteria** | • At least one aggregate metric (e.g. active users, segment distribution)<br>• Dashboard or endpoint returns live data from stores<br>• No business logic in UI; read-only access to derived data |
| **Risks & Mitigations** | **Risk:** Heavy queries impact ingestion/scoring.<br>**Mitigation:** Read replicas or separate analytics DB; pagination. |

---

## Phase 6: Test Plan + Monitoring + Rollout

| Attribute | Content |
|-----------|---------|
| **Objective** | Formalize testing, monitoring, and rollout process. |
| **Deliverables** | Test plan doc, E2E tests for critical paths, monitoring dashboard, rollout runbook. |
| **Acceptance Criteria** | • E2E test: ingest (both V1 event types) → score → view result + timeline<br>• Metrics exported (events_ingested, score_calc_duration, etc.)<br>• Rollback procedure documented |
| **Risks & Mitigations** | **Risk:** Insufficient observability delays incident response.<br>**Mitigation:** Structured logs + metrics from Phase 0; add alerts in Phase 6. |

---

# 2. Backlog (Ticket List)

| # | Title | Description | Priority | Dependencies | Acceptance Criteria |
|---|-------|-------------|----------|--------------|---------------------|
| 1 | Project scaffold | Create repo structure, package manifest, README | P0 | — | Dependencies install; README has run instructions |
| 2 | Dev scripts | Add `dev`, `run`, `test` scripts | P0 | 1 | `./scripts/dev` starts env; `./scripts/test` runs tests |
| 3 | Config management | Load config from env/files (DB, ports) | P0 | 1 | Config validated at startup; fail fast on missing required vars |
| 4 | Structured logging | Integrate structured logger (JSON, trace_id) | P0 | 1 | Logs include module, level, trace_id; no PII |
| 5 | DB migrations | Add migration tool and initial schema for User, Event, Score, Segment, State | P0 | 1 | Migrations run up/down cleanly |
| 6 | Event schema registry | Define EventSchema entity and versioned schemas | P0 | 5 | Registry returns schema for event_type + schema_version |
| 7 | Event taxonomy v1 | Define `article_view` and `newsletter_click` event types (schema v1) | P0 | 6 | Both schemas validated; required fields per Event Contract documented |
| 8 | Event Validator | Implement validation against schema registry | P0 | 6, 7 | Invalid payloads rejected with error code; valid pass |
| 9 | Deduplication Service | Check event_id (primary dedup key); no-op on duplicate | P0 | 5 | Duplicate event_id → no-op, 200, structured log; no duplicate rows |
| 10 | Event Store | Append-only event persistence | P0 | 5, 8 | Events appended; no updates; partitioned by user_id + time |
| 11 | Event Ingest handler | Accept events, validate, dedupe, store | P0 | 8, 9, 10 | E2E: valid event stored; duplicate rejected |
| 12 | Idempotency contract | Document and enforce event_id dedup semantics | P0 | 11 | Same event_id → no-op, 200; documented; soft dedup not in V1 |
| 13 | Score Calculator | Compute raw score per V1 formula (article_view=1, newsletter_click=2) | P0 | 10 | Deterministic; 30-day window; unit tests with fixed inputs |
| 14 | Scoring rules config | Versioned scoring rule definitions | P0 | 5, 13 | Rules loaded by version; version in audit |
| 15 | Score Normalizer | Map raw score to 0–100 (linear min-max, configurable bounds) | P0 | 13 | Output in range; deterministic; default raw_max=50 |
| 16 | Score Store | Persist score snapshots | P0 | 5, 15 | Latest score queryable per user; history append-only |
| 17 | Score audit log | Log score changes with contributing_event_ids | P0 | 16 | Every score write has audit record (old, new, rule_version, contributing_event_ids) |
| 18 | Replay mechanism | Recompute scores from event history | P0 | 10, 13, 16 | Same events ⇒ same scores; no corruption |
| 19 | Segment rules config | Define segment thresholds and conditions | P1 | 16 | Rules evaluable; priority order defined |
| 20 | Segment Engine | Assign segment from latest score + rules | P1 | 16, 19 | Segment output; segment change logged |
| 21 | Segment Store | Persist segment assignments | P1 | 5, 20 | Current segment queryable; history append-only |
| 22 | Churn Detector | Evaluate churn signals, emit state | P1 | 16, 20 | Churn state transition logged |
| 23 | High-Value Detector | Evaluate high-value criteria | P1 | 16, 20 | High-value state transition logged |
| 24 | State Machine (basic) | Process state transitions; persist | P1 | 5, 22, 23 | State history append-only; no event mutation |
| 25 | Analytics: active users | Aggregate count of active users in window | P1 | 16 | Query returns count; configurable window |
| 26 | Analytics: segment distribution | Count users per segment | P1 | 21 | Query returns distribution |
| 27 | Analytics query layer | Abstraction for analytics queries | P1 | 25, 26 | Queries read-only; no write to event/score |
| 28 | Minimal dashboard page | Single page showing score + segment for user | P1 | 16, 21, 27 | User ID input; displays latest score and segment |
| 29 | Internal API: get user score | Endpoint to fetch latest score for user | P0 | 16 | GET returns score; 404 if none |
| 30 | Internal API: get user segment | Endpoint to fetch current segment | P1 | 21 | GET returns segment; 404 if none |
| 31 | E2E test: ingest → score → view → timeline | Full pipeline test | P0 | 11, 18, 29, 39 | Test passes; deterministic; timeline returns contributing events |
| 32 | Metrics: events_ingested | Counter for ingested events | P0 | 11 | Metric exported |
| 33 | Metrics: score_calc_duration | Histogram for score calc time | P0 | 13 | Metric exported |
| 34 | Metrics: score_calc_errors | Counter for calc failures | P1 | 13 | Metric exported |
| 35 | Health check endpoint | Liveness/readiness probes | P0 | 1 | Returns 200 when healthy |
| 36 | Test plan document | Document test strategy, coverage targets | P1 | 31 | Strategy documented; critical paths listed |
| 37 | Rollout runbook | Steps for deploy and rollback | P1 | — | Runbook reviewed; rollback tested |
| 38 | Data retention config | Configurable retention for events, scores | P2 | 5 | Policy applied; purge logged |
| 39 | Internal API: get user timeline | GET /internal/users/:id/timeline for event verification | P0 | 10 | Returns events list; 404 if user has none |
| 40 | Replay API or script | Trigger full or partial replay | P2 | 18 | Replay runs; scores updated |

---

# 3. Minimal Runnable Vertical Slice (V1)

## Definition

The smallest runnable system that proves the core flow: **ingest two event types → store them → compute one user score from both → expose the result and timeline**.

## In Scope (V1)

| Component | Scope |
|-----------|--------|
| **Event types** | Two: `article_view` (schema v1), `newsletter_click` (schema v1) |
| **Ingestion** | Single ingest endpoint; validate → dedupe by event_id → store |
| **Storage** | Append-only event store; score store with latest-per-user |
| **Scoring** | One score type (`engagement`); deterministic formula using both event types |
| **Exposure** | `GET /internal/users/:id/score` (latest score) and `GET /internal/users/:id/timeline` (events list) |

## Out of Scope (V1)

- Segmentation
- Churn / high-value detection
- Analytics aggregates
- Dashboard UI (optional: minimal HTML page showing score)
- Soft dedup (idempotency_key)
- Real-time score update (batch only for V1)
- Production hardening (auth, rate limiting, etc.)

## Definition of Done (V1)

1. **Ingest**: POST event with `article_view` or `newsletter_click` → 201 + event_id; exact duplicate `event_id` → 200 (no-op); same `event_id` with different payload → 409 CONFLICT.
2. **Store**: Event visible in event store; no duplicate event_ids.
3. **Score**: Trigger score calc (manual or on ingest) → score computed from both event types per defined formula.
4. **Read**: GET `/internal/users/:id/score` returns `{ score: number, computed_at: string }` or 404.
5. **Recalc trigger**: Score recomputed on every successful event ingestion for affected user.
6. **Timeline**: GET `/internal/users/:id/timeline` returns `{ events: [...] }` for verification.
7. **Replay**: Full recompute from event log → same score as before.
8. **Audit**: Every score change produces audit record per Audit Record Schema (including raw_score, raw_min, raw_max, normalization_version).

---

## Event Contract (V1)

### Required Fields (All Events)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `event_id` | UUID | Yes | Immutable unique identifier; primary dedup key |
| `event_name` | string | Yes | Semantic type: `article_view` or `newsletter_click` |
| `event_version` | integer | Yes | Schema version (1 for V1) |
| `occurred_at` | ISO 8601 | Yes | Event occurrence time (UTC) |
| `user_id` | string | Yes | Canonical user identifier |
| `anonymous_id` | string | No | Anonymous identifier (optional) |
| `session_id` | string | No | Session identifier (optional) |
| `source` | enum | Yes | `newsletter` \| `web` |
| `content_id` | string | Yes | Article/asset identifier |
| `metadata` | object | No | Arbitrary key-value extensions |

### Event Versioning Rule

- **Backward compatibility**: New versions add optional fields only; required fields never removed.
- **Validation**: Events validated against schema for `(event_name, event_version)`.
- **Reject**: Unknown `event_name` or unsupported `event_version` → 400 INVALID_EVENT.

### Event Version Handling

| Scenario | Behavior |
|----------|----------|
| **Unknown event_version** | Reject with 400 `INVALID_EVENT_VERSION`; structured log at WARN; do not store. |
| **Unknown event_name** | Reject with 400 `INVALID_EVENT_NAME`; structured log at WARN; do not store. |
| **Supported (event_name, event_version)** | Proceed to validation. |

### Validation Strictness

| Field Type | Behavior |
|------------|----------|
| **Required fields** | Missing or null → reject 400 `MISSING_FIELD` with field name; do not store. |
| **Optional fields** | Omitted or null → accept; validator ignores. |
| **Extra fields** | Ignore (forward compatibility); do not fail. |
| **Type mismatch** | Reject 400 `INVALID_FIELD_TYPE` with field name. |

### Forward Compatibility Strategy

- **Consumer**: Ignore unknown fields in payload; never fail on extra keys.
- **Producer**: May add optional fields in new schema versions without breaking existing consumers.
- **V1 scope**: Only `event_name` ∈ {`article_view`, `newsletter_click`} and `event_version` = 1 accepted; all others rejected.

### JSON Schema Example: article_view (v1)

```
{
  "event_id": "550e8400-e29b-41d4-a716-446655440000",
  "event_name": "article_view",
  "event_version": 1,
  "occurred_at": "2025-02-11T14:30:00.000Z",
  "user_id": "usr_abc123",
  "anonymous_id": null,
  "session_id": "sess_xyz789",
  "source": "web",
  "content_id": "art_12345",
  "metadata": { "scroll_depth": 75 }
}
```

### JSON Schema Example: newsletter_click (v1)

```
{
  "event_id": "660e8400-e29b-41d4-a716-446655440001",
  "event_name": "newsletter_click",
  "event_version": 1,
  "occurred_at": "2025-02-11T15:00:00.000Z",
  "user_id": "usr_abc123",
  "anonymous_id": null,
  "session_id": null,
  "source": "newsletter",
  "content_id": "art_12345",
  "metadata": { "link_type": "article" }
}
```

---

## Idempotency & Deduplication (V1)

| Aspect | Specification |
|--------|---------------|
| **Primary dedup key** | `event_id` (strict) |
| **Exact duplicate** | No-op: do not insert; return 200 with existing `event_id`; log at INFO. |
| **Soft dedup** | Not in V1 (e.g. idempotency_key for retries deferred to later phase) |

### Dedup Edge Case: Same event_id, Different Payload

| Scenario | Behavior |
|----------|----------|
| **event_id exists, payload identical** | No-op; return 200; log `dedup_skip`. |
| **event_id exists, payload differs** | **Reject with 409 CONFLICT**; do not overwrite; structured log at WARN: `{"action":"dedup_conflict","event_id":"...","reason":"payload_mismatch"}`. |

**Rationale**: `event_id` is the canonical identity. A differing payload with the same `event_id` indicates a client error or data corruption; overwriting would violate immutability and audit integrity. Rejecting forces the client to correct the event_id or payload.

---

## Scoring Model (V1)

### Deterministic Formula

| Event | Weight | Contribution |
|-------|--------|--------------|
| `article_view` | 1 | +1 per event |
| `newsletter_click` | 2 | +2 per event |

**Raw score** = Σ (weight per event) for events in scoring window.

**Example**: 5 article_views + 2 newsletter_clicks → raw = 5×1 + 2×2 = 9.

### Normalization (0–100)

| Aspect | Specification |
|--------|---------------|
| **Method** | Linear min-max. |
| **Exact formula** | `normalized = min(100, max(0, round((raw_score - raw_min) / (raw_max - raw_min) * 100, 2)))` |
| **Score cap** | When `raw_score > raw_max`: formula yields > 100; `min(100, ...)` caps at **100**. No overflow. |
| **Floor** | When `raw_score < raw_min`: formula yields < 0; `max(0, ...)` floors at **0**. |
| **Configurability** | `raw_min` and `raw_max` are **configurable** (e.g. `SCORING_RAW_MIN`, `SCORING_RAW_MAX`). Default: `raw_min=0`, `raw_max=50`. |
| **Edge case** | If `raw_max = raw_min`: return **0** (avoid division by zero). |

### Scoring Time Window

| Aspect | Specification |
|--------|---------------|
| **Window type** | Rolling 30-day window (configurable; e.g. `SCORING_WINDOW_DAYS=30`). |
| **Reference field** | `occurred_at` timestamp, interpreted as UTC. |
| **Future events** | Exclude events with `occurred_at > now` (UTC). |
| **Boundary** | **Inclusive start**, **exclusive end**: `occurred_at >= window_start` AND `occurred_at < window_end`. |

#### Time Window End Strategy (V1)

| Option | Definition | Trade-off |
|--------|------------|-----------|
| **A) True rolling** | `window_end = now_utc` | More precise; window moves every second; slightly more complex to reason about in tests and reports (e.g. "users as of midnight"). |
| **B) Day-aligned** | `window_end = floor(now_utc to day)` | Stable boundary; reproducible "snapshot" per calendar day; easier for reporting and batch jobs. |

**V1 choice**: **B) Day-aligned**. `window_end = floor(now_utc to day)`; `window_start = window_end - 30 days`. Events within `[window_start, window_end)` are included. Rationale: deterministic day boundaries simplify testing, replay, and analytics; V1 does not require sub-day precision for the scoring window.

### Recomputation Method

1. Read all events for user where `occurred_at` within window, ordered by `occurred_at`.
2. Apply formula (deterministic; no side effects).
3. Overwrite score for user in Score Store.
4. Write audit record with full schema (see § Audit Record Schema).

### Concurrency & Atomicity Rule

| Requirement | Specification |
|-------------|---------------|
| **(a) Read source** | Score recalculation **must read from the authoritative persisted event log** only. No in-memory counters, no ephemeral state. |
| **(b) Atomicity per user** | Score update (read events → compute → write score + audit) must be **atomic per user**. Either the full operation succeeds or it is retried; no partial writes. |
| **(c) Race prevention** | During concurrent event ingestion for the same user, prevent race conditions. Use per-user locking, optimistic concurrency, or serialized processing so that the final score reflects all events and is deterministic. |
| **No in-memory counters** | Score updates **must not rely on in-memory counters**. Every recalculation derives exclusively from the event log. |

### Recalculation Trigger (V1)

| Option | V1 Choice | Justification |
|--------|-----------|---------------|
| (a) On every event ingestion | **Yes** | Keeps score fresh with minimal latency; V1 volume low enough for sync/async per-user recalc. |
| (b) Scheduled batch | No | Deferred to scale-out phase when per-ingest becomes costly. |
| (c) On read | No | Would hide staleness; not suitable for engagement signals. |

**V1 specification**: Trigger score recomputation **on every successful event ingestion** for the affected user. May be sync (blocking 201) or async (201 immediately, recalc in background); document chosen mode. If async, GET `/internal/users/:id/score` may return stale until recalc completes.

### Failure Handling Strategy

**Scenario**: Event ingestion succeeds; score recomputation fails.

| Aspect | Specification |
|--------|---------------|
| **Logical transaction** | Ingestion and recompute are **not** part of a single atomic transaction. Event Store write commits first; recompute is a separate step. Rationale: Event log is the source of truth; score is derived. Losing a score update is recoverable; losing an event is not. |
| **Retry strategy** | On recalc failure: retry with exponential backoff (e.g. 3 attempts). If all fail: emit structured log at ERROR; optionally enqueue for later retry (dead-letter or background job). Event remains stored; recalc can be triggered by replay or scheduled job. |
| **Idempotency** | Recompute is idempotent: same event set ⇒ same score. Retries and manual replay produce the same result. No duplicate audit records for the same logical recomputation (define "same" as: same user, same contributing_event_ids, same recalc trigger). |
| **Audit in failure case** | If recompute fails: **no audit record**. Audit is written only on successful score write. Failed attempts may be logged (e.g. `recalc_failed`) but do not produce an audit row. When retry succeeds, audit record is written as normal. |
| **Client impact** | Sync mode: 201 only after both ingest and recalc succeed; on recalc failure return 5xx, client may retry (event dedup by event_id will no-op duplicate). Async mode: 201 after ingest; recalc runs in background; client sees 201 even if recalc later fails; GET score may return stale until retry/scheduled job succeeds. |

| Requirement | Specification |
|-------------|---------------|
| **Score change audit** | Every score write produces audit record conforming to Audit Record Schema. |
| **Verification endpoint** | `GET /internal/users/:id/timeline` returns events list (event_id, event_name, occurred_at, content_id) for the user, for verification and debugging |

### Audit Record Schema

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | string | Yes | User whose score changed |
| `previous_score` | number \| null | Yes | Normalized score before recomputation; null if first computation |
| `new_score` | number | Yes | Normalized score after recomputation (0–100) |
| `raw_score` | number | Yes | Raw score before normalization |
| `raw_min` | number | Yes | Normalization lower bound used for this computation |
| `raw_max` | number | Yes | Normalization upper bound used for this computation |
| `normalization_version` | string | Yes | Version identifier for normalization algorithm/config (e.g. `"v1"` or config hash) |
| `contributing_event_ids` | array of string | Yes | Ordered list of event_ids used in calculation |
| `recalculation_timestamp` | ISO 8601 | Yes | When recomputation completed (UTC) |
| `trigger_reason` | string | Yes | One of: `event_ingestion`, `manual_replay`, `scheduled_batch` (V1 uses `event_ingestion` or `manual_replay` only) |

**Historical score interpretation**: When interpreting a historical score, the stored audit record must be used. The `raw_min`, `raw_max`, and `normalization_version` fields enable correct interpretation of `new_score`; replay or comparison across config changes requires these parameters.

---

## V1 Run Path

```
POST /events
  { event_id, event_name: "article_view"|"newsletter_click", event_version: 1, ... }
  → validate → dedupe by event_id → store
  → [sync or async] compute score
  → 201 (or 200 if duplicate event_id)

GET /internal/users/:userId/score
  → read latest score
  → 200 { score, computed_at } or 404

GET /internal/users/:userId/timeline
  → read events for user
  → 200 { events: [...] }
```

---

# 4. Repository Structure

## V1 Simplified Structure (4–5 Top-Level Modules)

Defer: `analytics/`, `governance/` (retention), `state/` (churn, high-value) to later phases. V1 keeps only event, scoring, api, schemas, and tests.

```
rouleur-insight-engine/
├── README.md
├── ARCHITECTURE.md
├── IMPLEMENTATION_PLAN.md
├── package.json                    # or requirements.txt / pyproject.toml
├── .env.example
├── .gitignore
│
├── event/                          # Module 1: Event ingestion + storage
│   ├── validator
│   ├── deduplication
│   ├── store
│   └── ingest
│
├── scoring/                        # Module 2: Score calculation + storage + audit
│   ├── calculator
│   ├── normalizer
│   ├── store
│   ├── replay
│   └── audit
│
├── api/                            # Module 3: HTTP handlers (events, internal, health)
│   ├── events
│   ├── internal
│   └── health
│
├── schemas/                        # Module 4: Event schema definitions
│   ├── article_view_v1.json
│   ├── newsletter_click_v1.json
│   └── registry
│
├── config/
│   ├── default.yaml
│   └── development.yaml
│
├── migrations/
│   ├── 001_initial.sql
│   └── ...
│
├── scripts/
│   ├── dev
│   ├── run
│   ├── test
│   └── replay
│
└── tests/                          # Module 5: Unit, integration, e2e
    ├── unit/
    ├── integration/
    └── e2e/
```

## Deferred to Later Phases

| Path | Phase | Purpose |
|------|-------|---------|
| `segmentation/` | 4 | Segment engine, segment store |
| `state/` | 4 | Churn detector, high-value detector |
| `analytics/` | 5 | Aggregation queries |
| `governance/` | 6+ | Retention, data lifecycle |
| `dashboard/` | 5 | Internal dashboard UI |

## V1 Module Ownership

| Path | Responsibility |
|------|----------------|
| `event/` | Validation, dedup by event_id, append-only storage |
| `scoring/` | Calculation, normalization, replay, audit (contributing_event_ids) |
| `api/` | HTTP handlers; no business logic |
| `schemas/` | Event schema definitions and registry |
| `tests/` | Unit, integration, e2e |

---

# Document Control

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2025-02-11 | Initial implementation plan |
| 1.1 | 2025-02-11 | Hardened specs: V1 event contract, scoring formula, dedup (event_id), audit (contributing_event_ids), timeline endpoint, simplified repo |
| 1.2 | 2025-02-11 | V1 hardening: event version handling, validation strictness, dedup payload-mismatch (409), normalization formula, recalc trigger (on ingest), full audit schema |
| 1.3 | 2025-02-11 | Final hardening: audit (raw_score, raw_min, raw_max, normalization_version), concurrency/atomicity rule, time window boundaries |
| 1.4 | 2025-02-11 | Time window end strategy (B: day-aligned), failure handling (ingestion vs recalc, retry, audit, idempotency) |
