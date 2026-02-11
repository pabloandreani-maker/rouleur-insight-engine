# Rouleur Insight Engine

## Architecture Document v1.0

A behavioral intelligence and engagement scoring system for premium media—designed for production-grade scalability, maintainability, and future machine learning integration.

---

# 1. System Domain Breakdown

## 1.1 Core Domains

| Domain | Purpose | Boundary |
|--------|---------|----------|
| **Event Domain** | Ingest, validate, deduplicate, and persist raw behavioral signals | Receives external events; outputs validated, stored events |
| **Identity Domain** | Resolve and unify user identity across sessions and devices | Anonymous to known mapping; no behavioral logic |
| **Scoring Domain** | Calculate, normalize, and version engagement scores | Pure computation; reads events, outputs scores |
| **Segmentation Domain** | Classify users into segments based on scores and rules | Consumes scores; outputs segment assignments |
| **State Domain** | Model explicit user state transitions (churn, inactivity, high-value) | Event-driven state machine; no scoring logic |
| **Analytics Domain** | Aggregate metrics, reporting, internal dashboards | Read-only consumption of derived data |
| **Governance Domain** | Retention, audit, logging, compliance | Cross-cutting; constrains all domains |

## 1.2 Domain Dependencies (Read Direction)

```
Event Domain
    ↓
Identity Domain (resolves event identity)
    ↓
Scoring Domain (consumes events)
    ↓
Segmentation Domain (consumes scores)
    ↓
State Domain (consumes scores + segments)
    ↓
Analytics Domain (consumes all derived data)
```

Governance Domain sits orthogonal to all; it observes and constrains but does not participate in core flow.

---

# 2. Module Separation

## 2.1 Module Map

| Module | Domain | Consumes | Produces |
|--------|--------|----------|----------|
| **Event Ingest** | Event | Raw payloads | Validated event records |
| **Event Store** | Event | Validated events | Event log (append-only) |
| **Event Validator** | Event | Raw payloads | Validation result + normalized event |
| **Deduplication Service** | Event | Event candidates | Deduplicated event IDs |
| **Identity Resolver** | Identity | Event identity signals | Unified user ID |
| **Score Calculator** | Scoring | Event set + config | Raw score values |
| **Score Normalizer** | Scoring | Raw scores | Normalized 0–100 scores |
| **Score Store** | Scoring | Normalized scores | Score history, latest scores |
| **Segment Engine** | Segmentation | Scores + rules | Segment assignments |
| **State Machine** | State | Scores, segments, events | State transition records |
| **Churn Detector** | State | State + behavioral signals | Churn risk indicators |
| **High-Value Detector** | State | Scores + segment | High-value flag |
| **Analytics Aggregator** | Analytics | Stored events, scores, segments | Aggregated metrics |
| **Audit Logger** | Governance | All module actions | Audit trail |
| **Retention Manager** | Governance | Policy + timestamps | Retention decisions |

## 2.2 Isolation Rules

- **Event Ingest** never calls **Score Calculator**.
- **Score Calculator** never writes to **Event Store**.
- **Segment Engine** only reads from **Score Store**; never mutates events.
- **State Machine** only reads; writes only to its own state tables.
- All cross-module communication uses defined contracts (events, queues, or APIs).

---

# 3. Explicit Module Responsibilities

## 3.1 Event Layer

| Module | Responsibility | Does Not |
|--------|----------------|----------|
| Event Ingest | Accept events, route to validator, ensure idempotency key handling | Calculate scores, persist without validation |
| Event Validator | Schema validation, version resolution, required-field checks | Deduplicate, store |
| Deduplication Service | Check idempotency keys, return accept/reject | Validate schema, interpret content |
| Event Store | Append-only persistence, partition by user and time | Deduplicate, transform, score |

## 3.2 Scoring Layer

| Module | Responsibility | Does Not |
|--------|----------------|----------|
| Score Calculator | Apply scoring rules, aggregate event contributions, produce raw score | Ingest events, normalize, segment |
| Score Normalizer | Map raw scores to 0–100 scale using defined algorithm | Change raw score logic, segment |
| Score Store | Persist score snapshots, maintain latest-per-user, support point-in-time reads | Calculate, validate events |

## 3.3 Segmentation & State Layer

| Module | Responsibility | Does Not |
|--------|----------------|----------|
| Segment Engine | Evaluate rules against scores, assign segment, record segment change | Modify scores, ingest events |
| State Machine | Process state transition events, persist state history | Calculate scores, interpret event semantics |
| Churn Detector | Evaluate churn signals, emit churn risk state | Ingest events, score |
| High-Value Detector | Evaluate high-value criteria, emit high-value state | Segment, ingest |

## 3.4 Governance Layer

| Module | Responsibility | Does Not |
|--------|----------------|----------|
| Audit Logger | Capture score changes, segment changes, state transitions, configuration changes | Filter, aggregate, score |
| Retention Manager | Apply retention policy, schedule purges, maintain audit of deletions | Score, segment, ingest |

---

# 4. Data Model Design

## 4.1 Normalized Entity Structure

### Core Entities

| Entity | Primary Key | Purpose |
|--------|-------------|---------|
| **User** | `user_id` (UUID) | Canonical identity; minimal PII as per GDPR |
| **Event** | `event_id` (UUID) + `idempotency_key` (optional) | Immutable event record |
| **Score** | `user_id` + `score_type` + `computed_at` | Point-in-time score snapshot |
| **Segment** | `user_id` + `segment_id` + `assigned_at` | Segment assignment with history |
| **State** | `user_id` + `state_type` + `transitioned_at` | State transition record |

### Supporting Entities

| Entity | Purpose |
|--------|---------|
| **EventSchema** | Versioned event schema definitions |
| **ScoringRule** | Versioned scoring rule configuration |
| **SegmentRule** | Versioned segment threshold rules |
| **AuditLog** | Immutable audit trail |
| **DeduplicationIndex** | Idempotency key → event_id mapping (TTL-based) |

### Relationship Rules

- One **User** has many **Event** (1:N).
- One **User** has many **Score** (1:N over time).
- One **User** has many **Segment** (1:N over time; current segment is latest).
- One **User** has many **State** (1:N over time).

## 4.2 Extensibility Approach

- New event types: add to **EventSchema** with new `schema_version`.
- New score types: add `score_type` enum/value; scoring rules reference it.
- New segments: add **SegmentRule**; Segment Engine evaluates without schema change.
- New states: add `state_type`; State Machine handles via configuration.

---

# 5. Business Logic Model

## 5.1 Scoring Logic (Deterministic)

- **Input**: Event set for user within scoring window, scoring rules (versioned).
- **Process**: Apply rule weights, aggregate by category, time-decay optional.
- **Output**: Raw score per `score_type`.
- **Reproducibility**: Same events + same rule version ⇒ same raw score.

## 5.2 Normalization Logic

- **Input**: Raw score, normalization config (min, max, percentiles).
- **Process**: Linear or percentile-based mapping to 0–100.
- **Output**: Normalized score (0–100).

## 5.3 Segmentation Logic

- **Input**: Latest scores per user, segment rules (thresholds, conditions).
- **Process**: Evaluate rules in priority order; first match wins.
- **Output**: Segment assignment.

## 5.4 State Transition Logic

- **Input**: Segment change event, inactivity threshold, churn signals, high-value criteria.
- **Process**: Explicit state machine; transitions logged.
- **Output**: New state record (churn_risk, inactive, high_value, etc.).

---

# 6. Event Taxonomy and Versioning Strategy

## 6.1 Event Categories

| Category | Examples | Scoring Relevance |
|----------|----------|-------------------|
| **Consumption** | Article view, video play, podcast listen | High |
| **Engagement** | Share, comment, bookmark, reaction | High |
| **Subscription** | Subscribe, upgrade, renew | Critical |
| **Session** | Session start, session end | Medium |
| **Identity** | Login, device link | Low (identity only) |
| **Preference** | Opt-in, consent change | Governance |

## 6.2 Event Schema Versioning

| Field | Purpose |
|-------|---------|
| `event_type` | Semantic type (e.g., `article_view`) |
| `schema_version` | Version of event payload structure |
| `event_id` | Immutable unique identifier |
| `idempotency_key` | Client-provided deduplication key |
| `user_id` or `anonymous_id` | Identity |
| `timestamp` | Event occurrence (UTC) |
| `payload` | Versioned JSON per schema |

## 6.3 Versioning Strategy

- **Backward compatibility**: New schema versions add optional fields only; required fields never removed.
- **Forward compatibility**: Consumer ignores unknown fields.
- **Deprecation**: Old versions supported for configurable retention; new events use latest version.
- **Validation**: Event Validator resolves schema by `event_type` + `schema_version`.

---

# 7. Data Flow Explanation

## 7.1 Event Ingestion Flow

```
Raw Event → Event Ingest (idempotency check)
    → Event Validator (schema + version)
    → Deduplication Service (accept/reject)
    → Event Store (append)
    → [Async] Publish "event_validated" (internal event)
```

## 7.2 Score Calculation Flow

```
"event_validated" / Batch trigger
    → Score Calculator (read events from Event Store)
    → Raw score computed (deterministic)
    → Score Normalizer (0–100)
    → Score Store (append snapshot)
    → [Async] Publish "score_updated"
```

## 7.3 Segmentation Flow

```
"score_updated" / Batch trigger
    → Segment Engine (read latest scores)
    → Evaluate SegmentRule
    → If segment changed → Segment Store + publish "segment_changed"
```

## 7.4 State Transition Flow

```
"segment_changed" / "score_updated" / Schedule
    → State Machine (evaluate transition rules)
    → Churn Detector (evaluate signals)
    → High-Value Detector (evaluate criteria)
    → State Store (append transition)
    → [Optional] Notify downstream (no direct mutation)
```

## 7.5 Replay Flow (Historical Recalculation)

```
Event Store (full or filtered by user/time)
    → Replay in order (by timestamp)
    → Score Calculator (batch)
    → Score Store (overwrite for recalc window)
    → Segment Engine (re-evaluate)
    → State Machine (re-evaluate)
```

Replay is safe because: (a) Event Store is append-only; (b) Score Calculator is deterministic; (c) no module mutates another's data during replay.

---

# 8. Scalability Strategy

## 8.1 Target: 500,000+ Users

| Layer | Strategy |
|-------|----------|
| **Event Ingestion** | Partition by `user_id` hash; horizontal scaling of ingest workers |
| **Event Store** | Partitioned by user_id + time window; sharding by user_id range |
| **Score Calculation** | User-partitioned jobs; parallel workers per partition |
| **Score Store** | Partition by `user_id`; index on `(user_id, score_type, computed_at)` |
| **Segment/State** | Same partitioning as Score Store; co-locate reads |

## 8.2 Throughput Assumptions

| Metric | Target | Approach |
|--------|--------|----------|
| Events/second | 1,000+ | Async queue, batch processing |
| Score recalc latency | &lt; 5 min (batch) | Partitioned compute |
| Real-time score (Phase 2) | Sub-second | Pre-aggregation + incremental calc |

## 8.3 Partitioning Principles

- All user-scoped data partitioned by `user_id`.
- Time-based partitioning for Event Store (e.g., daily/monthly).
- No cross-partition transactions in hot path.

---

# 9. Failure Handling Strategy

## 9.1 Failure Scenarios and Mitigations

| Scenario | Mitigation |
|----------|------------|
| Duplicate event ingested | Deduplication Service rejects; no corruption |
| Validator failure | Reject event; return 4xx; client retries with idempotency |
| Event Store write failure | Retry with idempotency; dead-letter queue after N attempts |
| Score Calculator failure | Job retry; no partial write; replay from last checkpoint |
| Score Store write failure | Transaction rollback; recalc retried |
| Segment Engine inconsistency | Re-evaluate from Score Store; no event mutation |
| Partial replay | Checkpoint per partition; resume from last successful |

## 9.2 Idempotency Guarantees

- Event Ingest: Same `idempotency_key` ⇒ same `event_id`; no duplicate append.
- Score recalculation: Idempotent given same event set; overwrite semantics for window.
- Segment assignment: Idempotent given same scores; last-write-wins for current segment.

## 9.3 Degradation Modes

- **Event backlog**: Throttle non-critical event types; prioritize subscription/engagement.
- **Score lag**: Serve stale scores with staleness indicator; continue batch processing.
- **Store unavailability**: Read replicas; failover; circuit breaker for writes.

---

# 10. Performance Considerations

## 10.1 Latency Budgets

| Operation | Target | Notes |
|-----------|--------|------|
| Event ingest (sync path) | &lt; 200ms | Validate + dedup + acknowledge |
| Event ingest (async persist) | &lt; 5s | Queue to store |
| Batch score calculation | &lt; 5 min per partition | Depends on event volume |
| Score read (latest) | &lt; 50ms | Indexed by user_id |

## 10.2 Optimization Strategies

- **Event Store**: Append-only; no updates; bulk inserts.
- **Score Store**: Latest score cached/materialized view for hot reads.
- **Segment reads**: Denormalized current segment per user for fast lookup.
- **Analytics**: Pre-aggregated tables; batch jobs; no live event scanning.

## 10.3 Resource Planning

- Event Store: High write throughput; SSD; compression.
- Score Store: Moderate write; high read; indexing on user + time.
- Compute: Stateless workers; scale on queue depth.

---

# 11. Security and Data Isolation

## 11.1 Data Minimization (GDPR)

| Principle | Implementation |
|-----------|----------------|
| Purpose limitation | Events stored only for scoring/analytics; no secondary use without consent |
| Minimization | No PII in Event payload unless required; user table minimal |
| Retention | Retention Manager enforces defined periods |
| Erasure | Soft delete + purge; audit trail of deletions |

## 11.2 Isolation

| Concern | Approach |
|---------|----------|
| Tenant isolation (if multi-tenant) | Partition key includes tenant_id; row-level access |
| Internal vs external | Event ingest API isolated; internal modules on private network |
| PII handling | Encrypt at rest; restrict access; no PII in logs |

## 11.3 Audit and Compliance

- All score changes logged with `user_id`, `old_value`, `new_value`, `computed_at`, `rule_version`.
- Segment changes logged similarly.
- State transitions logged.
- Retention Manager logs all purges.

---

# 12. Observability and Monitoring Strategy

## 12.1 Metrics

| Metric | Type | Purpose |
|--------|------|---------|
| `events_ingested_total` | Counter | Throughput |
| `events_rejected_total` | Counter | Validation/dedup failures |
| `events_duplicate_total` | Counter | Dedup hit rate |
| `score_calc_duration_seconds` | Histogram | Performance |
| `score_calc_errors_total` | Counter | Failures |
| `segment_change_total` | Counter | Segmentation activity |
| `state_transition_total` | Counter | State machine activity |
| `replay_duration_seconds` | Histogram | Recalc performance |

## 12.2 Anomaly Detection

- **Scoring anomaly**: Sudden mean/percentile shift in score distribution across cohort.
- **Ingestion anomaly**: Drop in event rate; spike in rejection rate.
- **Segment anomaly**: Unusual segment migration volume.

## 12.3 Logging Strategy

| Level | Use |
|-------|-----|
| Structured logs | JSON; trace_id, user_id (hashed), module, action |
| Audit logs | Immutable; separate store; retention per policy |
| No PII in application logs | User IDs hashed or omitted in non-audit logs |

## 12.4 Tracing

- Trace ID propagated from Event Ingest through Score Calculator.
- Enables debugging: event → score change correlation.
- Supports replay investigation.

---

# 13. Data Lifecycle and Retention Policy

## 13.1 Retention Tiers

| Data Type | Retention | Rationale |
|-----------|-----------|-----------|
| Raw events | Configurable (e.g., 24 months) | Scoring replay; analytics |
| Score history | Configurable (e.g., 12 months) | Trend analysis; audit |
| Segment history | Configurable (e.g., 12 months) | Migration analysis |
| State history | Configurable (e.g., 12 months) | Churn analysis |
| Deduplication index | 7 days (TTL) | Sufficient for idempotency |
| Audit logs | Per compliance (e.g., 7 years) | Legal requirement |

## 13.2 Lifecycle Actions

| Action | Trigger | Effect |
|--------|---------|--------|
| Archive | Retention threshold | Move to cold storage |
| Purge | Archive + purge policy | Hard delete; audit log retained |
| Anonymize | User erasure request | Replace user_id with anonymized token; retain structure |

## 13.3 Retention Manager Behavior

- Scheduled jobs evaluate policy against timestamps.
- Archive before purge; purge logged.
- No purge of AuditLog for compliance retention period.

---

# 14. Future Extensibility Model

## 14.1 Phase 2: Machine Learning Integration

| Current Design | ML-Ready Extension |
|----------------|-------------------|
| Deterministic scoring rules | ML model as alternative score source; A/B test against rule-based |
| Segment rules (thresholds) | ML classifier for segment; same interface (segment assignment) |
| Churn detector (rules) | ML churn model; output same state type |
| Score Normalizer (fixed algorithm) | ML-based normalization; versioned model |

## 14.2 Extension Points

- **Score Calculator**: Plugin interface for "score contributor"; rule-based and model-based contributors.
- **Segment Engine**: Pluggable "classifier"; rule engine and ML classifier implement same contract.
- **Event Store**: Schema evolution; new event types without core changes.
- **State Machine**: New state types via configuration; no code change for new transitions.

## 14.3 Phase 2 Data Requirements

- Event Store already supports full history for training.
- Score Store supports versioning for model comparison.
- Segment/State outputs can be used as labels for supervised learning.
- Feature store (future): consume from Event Store + Score Store; no redesign required.

## 14.4 Beyond Phase 2

- Real-time scoring: Incremental score update pipeline; same Score Calculator contract.
- Multi-tenant: Add tenant_id to partition key; already isolated by user.
- Graph expansion: User graph for social/cohort features; Identity Domain extension.
- Experimentation: Score/segment variants; same storage schema with `variant_id`.

---

# Document Control

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-02-11 | Architecture | Initial architecture document |

---

*This document defines the architectural foundation for Rouleur Insight Engine. Implementation must align with these principles; deviations require architecture review.*
