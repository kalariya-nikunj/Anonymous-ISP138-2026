# GFAC web ↔ GNDA API contract v1.1.0 (frozen 2026-12-16; v1.1.0 adds ADMIN_ACCOUNT_RECOVERY)

- **Shared file.** Any change needs a PR approved by both Nikunj and Aaryan. Additive optional fields are a minor bump; anything else is a major bump with a migration note.
- The machine-readable JSON Schemas and example files in `contracts/` are generated from this document in ticket GNDA-003. Until they exist, this document is authoritative. The synthetic examples are in `contracts/fixtures/*.json`.

## 1. Architecture of the contract

```
Browser ──HTTPS──► Next.js route handlers /api/v1/* (Aaryan) ──DataAdapter──► MockAdapter (contracts/fixtures, DEMO)
                                                                └──────────► PostgresAdapter ─► api_* views (Nikunj)
```
- The browser only ever calls `/api/v1/*`. Route handlers run server-side, check the session, role and MFA, call the adapter, and return the shapes below.
- **Permission, restriction and Screenshot-Safe filtering happen in the `api_*` views** (single implementation, ADR-0022). Route handlers never "fix up" or reinterpret domain rules. Each `api_*` view returns columns named exactly as the JSON fields below, in snake_case.
- All timestamps are ISO 8601 UTC strings. The UI converts them to IST. All money and figure values are **decimal strings**, never floats. A missing value is `null`, never `0` and never `""`.

## 2. Common envelope

```ts
type DataState = "LIVE" | "STALE" | "DEMO" | "PLANNED" | "UNAVAILABLE";

interface Meta {
  contract_version: "1.1.0";
  data_state: DataState;        // MockAdapter default "DEMO"; state-variant fixtures (e.g. events.stale.json) may carry STALE for UI tests
  data_source: "POSTGRES" | "MOCK";
  as_of: string | null;         // freshest underlying data (UTC)
  last_successful_cycle_at: string | null;
  stale_after_minutes: number;  // config; data_state STALE when exceeded
  screenshot_safe: boolean;     // true when server-side redaction applied
  synthetic: boolean;           // true for ALL fixtures: the UI must show the DEMO badge whenever synthetic=true, whatever data_state says
}
interface Ok<T>   { data: T; meta: Meta }
interface Page<T> { data: T[]; meta: Meta; page: { next_cursor: string | null; limit: number } }
interface ApiError {
  error: { code: "UNAUTHENTICATED" | "FORBIDDEN" | "MFA_REQUIRED" | "NOT_FOUND" | "VALIDATION_FAILED"
               | "CONFLICT" | "RATE_LIMITED" | "UNAVAILABLE" | "INTERNAL";
           message: string; request_id: string; details?: Record<string, string> };
}
```
HTTP status codes: 200, 201 (decision accepted), 400 VALIDATION_FAILED, 401 UNAUTHENTICATED, 403 FORBIDDEN or MFA_REQUIRED, 404, 409 CONFLICT, 429 (with a `Retry-After` header), 503 UNAVAILABLE (database unreachable; the UI shows UNAVAILABLE), 500.

**Pagination:** cursor-based. Pass `?limit=` (default 20, maximum 50) and `?cursor=<opaque>`. Cursors are opaque base64 keyset values that the server checks; the client never builds one. `next_cursor: null` means the end of the list.

**UI states each list or detail must render:**

| State | When |
|---|---|
| loading | request in flight |
| empty | `data: []` |
| stale | `meta.data_state === "STALE"` |
| demo | `meta.synthetic === true` |
| unavailable | a 503 response, or a `data_state` of UNAVAILABLE or PLANNED |
| error | any other error envelope, showing `request_id` |
| forbidden | 401 sends the user to `/login`, 403 shows a message |

## 3. Auth and roles

| Role | Access |
|---|---|
| VIEWER | All GET routes except `/control/audit` and `/control/config` (these are REVIEWER+). Can't write anything |
| REVIEWER | All GETs, plus POST review-decisions of the review types (§6). MFA (AAL2) required for any POST |
| ADMIN | Everything, including the ADMIN decision types, approvals and emergency restrictions. AAL2 required for every `/control` POST |

- The session is a Supabase Auth cookie (`@supabase/ssr`). Signup is disabled.
- Every route needs authentication. The only exception is `/api/v1/public/*`, which exists only when `PUBLIC_DEMO=true` (disabled by default) and serves only synthetic or public-permitted data.
- Rate limits: login is handled by Supabase. POST routes allow 30 requests per minute per user.

### GET /api/v1/me
```ts
interface Me { user_id: string; display_name: string; role: "VIEWER"|"REVIEWER"|"ADMIN"; aal: "aal1"|"aal2"; mfa_enrolled: boolean }
```

## 4. GNDA read endpoints

### GET /api/v1/status → `Ok<SystemStatus>` (Market News header, footer and freshness notices)
```ts
interface SystemStatus {
  collector: { last_cycle_status: "SUCCESS"|"PARTIAL"|"FAILED"|"SKIPPED"|null; last_attempted_at: string|null;
               last_successful_at: string|null; expected_interval_minutes: number; heartbeat_ok: boolean };
  coverage: CoverageCounts;
  ai: { available: boolean; budget_state: "OK"|"RATE_LIMITED"|"EXHAUSTED"|"DISABLED"; summaries_pending: number };
  notices: { code: "NOT_INVESTMENT_ADVICE"|"STALE_DATA"|"COLLECTOR_DOWN"|"PARTIAL_COVERAGE"|"AI_UNAVAILABLE"; text: string }[];
}
interface CoverageCounts { planned_source_groups: number; registered_publications: number; reviewed: number; enabled: number;
  operational: number; discovery_only: number; restricted_or_disabled: number; failing: number }
```

### GET /api/v1/events → `Page<EventCard>`
Query parameters (all optional, and they combine with AND):
- `category` (Category ID)
- `event_type`
- `priority` (HIGH|NORMAL|LOW)
- `verification_status`
- `entity_id`
- `publication_id`
- `session_context` (one of the 8 Market Session Context states)
- `from` and `to` (UTC dates, applied to occurrence or else first-seen time)
- `sort` (`recent`, the default, or `priority`)
- `limit`, `cursor`

```ts
type VerificationStatus = "OFFICIALLY_CONFIRMED"|"CORROBORATED"|"SINGLE_SOURCE"|"DISPUTED";
type CredibilityTier = "TIER_1_OFFICIAL"|"TIER_2_ESTABLISHED"|"TIER_3_GENERAL"|"TIER_4_LOW_ASSURANCE";
type SessionContext = "PRE_OPEN"|"MARKET_HOURS"|"POST_CLOSE"|"CLOSED_BEFORE_SESSION"|"CLOSED_WEEKEND"|"CLOSED_HOLIDAY"|"SPECIAL_SESSION"|"UNKNOWN";
interface EventCard {
  event_id: string; event_version: number;
  title: string;                        // neutral title; never impact wording
  category: { id: string; display: string }; event_type: { id: string; display: string };
  occurrence_time: string | null; occurrence_time_source: "explicit"|"inferred"|"publication_fallback"|"unknown";
  first_seen_at: string; updated_at: string;
  verification_status: VerificationStatus;
  priority: "HIGH"|"NORMAL"|"LOW"; priority_reasons: string[];
  lead_publication: { publication_id: string; name: string; credibility_tier: CredibilityTier } | null;
  evidence_count: { supporting: number; related: number; independent_origins: number };
  summary: { status: "VALIDATED"|"SUMMARY_PENDING"; text: string | null };   // text null unless VALIDATED + display permitted
  market_session: { context: SessionContext; publication_fallback: boolean };
  primary_entities: { entity_id: string; display_name: string; kind: string }[];
  lifecycle_status: "ACTIVE"|"SUPERSEDED"|"WITHDRAWN";
  has_material_correction: boolean;
}
```

### GET /api/v1/events/top?limit=3 → `Ok<EventCard[]>`
The footer strip: ordered by Priority, then freshness, authorised Events only.

### GET /api/v1/events/{event_id}?version=n → `Ok<EventDetail>` (latest version when `version` is omitted)
`EventDetail` is the Event Document (contract A1 plus the Q20 additions) **after** the Permission Envelope has been applied for private display, plus some display helpers:
```ts
interface EventDetail extends EventCard {
  schema_version: string; taxonomy_version: string; priority_policy_version: string; normalisation_policy_version: string;
  successor_event_ids: string[];
  secondary_tags: string[];
  entities: { entity_id: string; display_name: string; kind: string;
              role: "PRIMARY_SUBJECT"|"PARTICIPANT"|"MENTIONED"; evidence_revision_ids: string[] }[];
  unresolved_mentions: { mention_text: string; reason: string }[];
  facts: Fact[];
  attributed_claims: { claim_text: string; attributed_to: string; evidence_revision_ids: string[] }[];
  evidence: Evidence[];
  event_links: { event_id: string; link_type: string; title: string }[];
  summary: { status: "VALIDATED"|"SUMMARY_PENDING"; text: string|null; cited_revision_ids: string[];
             model: string|null; prompt_version: string|null; validated_at: string|null };
  timestamps: { occurrence_time: string|null; occurrence_time_provenance: string;
                source_original: { value: string; iana_zone: string|null } | null;
                collection_time: string; processing_time: string };
  market_session: { context: SessionContext; calendar_id: string; classified_timestamp: string|null;
                    publication_fallback: boolean; session_open: string|null; session_close: string|null;
                    next_regular_open: string|null; next_open_verified: boolean;
                    trading_calendar_version: string|null; calendar_source_refs: string[] };
  versions: { event_version: number; created_at: string; change_reason: string }[];
  corrections: { at: string; kind: "MATERIAL_CORRECTION"|"RETRACTION"|"DISPUTE"; note: string }[];
  restricted_fields: string[];   // names of fields withheld by the Permission Envelope (UI shows "withheld: licence")
}
interface Fact {
  metric: string; kind: "REPORTED"|"ESTIMATE"|"FORECAST"|"REVISED"|"ACTUAL";
  entity_id: string|null;
  figure: { canonical_value: string|null; currency: string|null; unit: string|null; original_scale: string|null;
            precision_qualifier: "EXACT"|"APPROXIMATE"|"LOWER_BOUND"|"UPPER_BOUND"|"RANGE";
            lower_bound: string|null; upper_bound: string|null; original_text: string|null };
  period: { original_label: string|null; resolved_start: string|null; resolved_end: string|null;
            resolution_status: "RESOLVED"|"UNRESOLVED"|null } | null;
  evidence_revision_ids: string[];
}
interface Evidence {
  revision_id: string; role: "SUPPORTING"|"RELATED_COVERAGE";
  publication_id: string; publication_name: string; credibility_tier: CredibilityTier;
  url: string|null;                     // null if linking not permitted; render with rel="noopener noreferrer"
  headline: string|null;                // null if display not permitted
  published_at: string|null; retrieved_at: string;
  syndicated: boolean; syndication_group: string|null;
  verification_relationship: "OFFICIAL_CONFIRMATION"|"INDEPENDENT_REPORT"|"SYNDICATED_COPY"|"ATTRIBUTED_CLAIM_SOURCE"|"CONTEXT";
}
```

### GET /api/v1/alerts?limit=20 → `Ok<Alert[]>` (bell panel)
```ts
interface Alert { alert_id: string; kind: "HIGH_PRIORITY_EVENT"|"MATERIAL_CORRECTION"|"EVENT_DISPUTED"|"VERIFICATION_CHANGED"
  |"CONNECTOR_BLOCKED"|"CONNECTOR_SILENT"; created_at: string; title: string; event_id: string|null; publication_id: string|null }
```

### GET /api/v1/data-states → `Ok<AgentComponentState[]>`
Badges for the future-Agent components in the five tabs:
```ts
interface AgentComponentState { component: "TICKER"|"KPI_BALANCES"|"STOCKS_MARKETS"|"IPO"|"MUTUAL_FUNDS"|"ACTION_TAKEN"
  |"INDIAN_INDICES"|"GLOBAL_INDICES"|"RATES_COMMODITIES"|"PAPER_TRADING"; data_state: DataState; owner_agent: string; note: string }
```
In v1 every component except Market News returns `DEMO` (the reference's demo values) or `PLANNED`. **Nothing returns `LIVE` until its Agent exists.**

## 5. Control Centre read endpoints (`/api/v1/control/*`)

All return `Ok<…>` or `Page<…>` and need VIEWER or above unless noted.

| Endpoint | Section | Shape |
|---|---|---|
| GET `/control/overview` | Intelligence Overview | `{ events_24h: number; by_category: {id:string;count:number}[]; by_verification: {status:VerificationStatus;count:number}[]; by_priority: {priority:string;count:number}[]; pending_reviews: number; status: SystemStatus }` |
| GET `/control/sources` (Page) | Source Coverage | `SourceRow[]`, filterable by `group_id`, `access_level`, `health_state` |
| GET `/control/sources/{publication_id}` | Source Coverage | `SourceRow & { terms_reviews: TermsReview[]; gaps: Gap[]; recent_failures: {at:string;error_class:string}[] }` |
| GET `/control/cycles` (Page) | Cycle Records | `CycleRecord[]` |
| GET `/control/cycles/{cycle_id}` | Cycle Records | `CycleRecord & { connectors: {publication_id:string;outcome:string;articles:number;error_class:string\|null}[] }` |
| GET `/control/operations` | Agent Operations | `{ heartbeat_ok:boolean; success_rate_7d:string\|null; failures_by_day:{date:string;count:number}[]; storage:{used_bytes:number;limit_bytes:number;threshold_state:"OK"\|"WARN_70"\|"CLEANUP_85"\|"PAUSE_95"}; quality_report:{version:string\|null;generated_at:string\|null;merge_precision:string\|"NOT_YET_MEASURED"} }` |
| GET `/control/ai-budget` | AI Budget | `{ state; daily_request_limit:number; used_today:number; input_tokens_today:number; output_tokens_today:number; resets_at:string\|null; cache_hits_today:number; failed_validations_today:number; pending_summaries:number; models:{light:string\|null;summary:string\|null} }` |
| GET `/control/review-queue` (Page) | Human Review Centre | `ReviewItem[]`, filter `kind` |
| GET `/control/review-decisions` (Page) | Human Review Centre | `ReviewDecision[]`, filter `status` |
| GET `/control/entities` (Page) | Entity Master Registry | `EntityRow[]`, filter `kind`, `verification_status`, `q` |
| GET `/control/entities/{entity_id}` | Entity Master Registry | `EntityRow & { identifiers:{scheme:string;value:string;valid_from:string\|null;valid_to:string\|null;source:string}[]; aliases:string[]; securities:{security_id:string;isin:string\|null;exchange:string\|null;symbol:string\|null}[]; fiscal_calendar:{fy_end_month:number\|null;naming:string\|null;source:string\|null}\|null }` |
| GET `/control/registry-coverage` | Entity Master Registry | `{ companies:number; securities:number; verified:number; partially_verified:number; indian:number; international:number; key_entities:number; pending_reviews:number; unresolved_mentions:number; conflicting:number; last_refresh_at:string\|null }` |
| GET `/control/outbox` | Notification Outbox | `{ latest_sequence:number; retained_from_sequence:number; by_type_24h:{type:string;count:number}[]; consumers:{consumer_id:string;cursor:number;lag:number;last_ack_at:string\|null;failed:number}[] }` |
| GET `/control/config` (REVIEWER+) | Admin Configuration | `{ policies:{name:string;version:string;activated_at:string}[]; emergency_restrictions:EmergencyRestriction[]; users:{user_id:string;display_name:string;role:string;mfa_enrolled:boolean}[] }` (ADMIN sees `users`) |
| GET `/control/audit` (Page, REVIEWER+) | Audit History | `{ audit_id:string; at:string; actor_user_id:string\|null; actor_kind:"USER"\|"COLLECTOR"; action:string; target:string; summary:string }[]` |

```ts
interface SourceRow { publication_id: string; name: string; source_group: { id: string; name: string; kind: "INTERNATIONAL_MEDIA"|"INDIAN_MEDIA"|"OFFICIAL" };
  media_owner: string|null; access_level: "OPEN"|"HEADLINE_AND_LINK"|"DISCOVERY_ONLY"|"UNAVAILABLE"; credibility_tier: CredibilityTier|null;
  review_status: "NOT_REVIEWED"|"IN_REVIEW"|"APPROVED"|"REJECTED"; activation: "DISABLED"|"ENABLED";
  health_state: "HEALTHY"|"DEGRADED"|"SILENT_FEED"|"FAILING"|"BLOCKED"|"DISABLED"; operational: boolean;
  last_fetch_at: string|null; last_new_article_at: string|null; latest_source_published_at: string|null;
  consecutive_failures: number; breaker: "CLOSED"|"OPEN"|"HALF_OPEN"; next_retry_at: string|null; last_error_class: string|null;
  open_gaps: number; restriction_reason: string|null }
interface TermsReview { review_id: string; reviewed_at: string; reviewer_user_id: string; outcome: string; terms_url: string|null; notes: string }
interface Gap { from: string; to: string|null; reason: string; recoverable: boolean }
interface CycleRecord { cycle_id: string; host_id: string; scheduled_at: string|null; started_at: string; completed_at: string|null;
  duration_ms: number|null; status: "SUCCESS"|"PARTIAL"|"FAILED"|"SKIPPED"|"RUNNING"; connectors_attempted: number; connectors_succeeded: number;
  connectors_failed: number; articles_collected: number; duplicates: number; relevant: number; filtered: number;
  events_created: number; events_updated: number; ai_requests: number; ai_input_tokens: number|null; ai_output_tokens: number|null; errors: number }
interface ReviewItem { item_id: string; kind: "UNRESOLVED_MENTION"|"BORDERLINE_GROUPING"|"CONTRADICTION"|"PENDING_CLASSIFICATION"
  |"ENTITY_SNAPSHOT_DIFF"|"TERMS_REVIEW"|"BLOCKED_CONNECTOR"|"MERGE_SPLIT_REQUEST"; created_at: string; target_ref: string; summary: string }
interface ReviewDecision { decision_id: string; decision_type: DecisionType; target_ref: string; target_version: number|null;
  proposed_by: string; proposed_at: string; justification: string; payload: Record<string, unknown>;
  requires_second_approval: boolean; approved_by: string|null; approved_at: string|null;
  status: "PROPOSED"|"APPROVED"|"REJECTED"|"APPLIED"|"FAILED_REVALIDATION"|"SUPERSEDED"; applied_at: string|null; apply_note: string|null }
interface EntityRow { entity_id: string; kind: string; display_name: string; country: string|null; verification_status:
  "VERIFIED"|"PARTIALLY_VERIFIED"|"PENDING_REVIEW"|"CONFLICTING_DATA"; key_entity: boolean; sectors: string[]; last_verified_at: string|null }
interface EmergencyRestriction { restriction_id: string; scope: "PUBLICATION"|"EVENT"|"ARTICLE"|"AI_PROCESSING"|"ALL_PUBLIC_DISPLAY";
  target_ref: string|null; reason: string; created_by: string; created_at: string; active: boolean }
```

## 6. Write endpoints (insert-only; applied later by the collector)

### POST /api/v1/control/review-decisions → 201 `Ok<ReviewDecision>`
Requires REVIEWER or ADMIN, AAL2, and a same-origin request. Body:
```ts
type DecisionType =
  // REVIEWER+
  | "RESOLVE_MENTION" | "CONFIRM_GROUPING" | "REJECT_GROUPING" | "REQUEST_MERGE" | "REQUEST_SPLIT"
  | "RESOLVE_CONTRADICTION" | "CLASSIFY_PENDING" | "APPROVE_ENTITY_DIFF"
  // ADMIN only (two-person approval where marked *)
  | "TERMS_REVIEW_RESULT" | "ACTIVATE_PUBLICATION"* | "CHANGE_ACCESS_LEVEL"* | "SET_CREDIBILITY_TIER"
  | "SET_KEY_ENTITY" | "UPDATE_AI_BUDGET" | "ACTIVATE_POLICY_VERSION" | "USER_ROLE_CHANGE"* | "REACTIVATE_CONNECTOR"
  | "ADMIN_ACCOUNT_RECOVERY"*;   // added in v1.1.0 (minor, additive): approved P5
interface SubmitDecision { decision_type: DecisionType; target_ref: string; target_version?: number;
  justification: string;            // required, min 10 chars; min 30 for ADMIN types
  payload: Record<string, unknown>; // per-type schema in contracts/ (GNDA-003)
  idempotency_key: string }         // client uuid; duplicate key returns the original decision
```
- Errors: 403 MFA_REQUIRED; 403 FORBIDDEN (wrong role for the type); 400 VALIDATION_FAILED; 409 CONFLICT (`target_version` is stale).
- A `202`-style note is shown in the UI: *"Recorded. The collector applies it in its next cycle. If the collector is down, it can't be applied yet."* The UI never promises a time.

### POST /api/v1/control/review-decisions/{decision_id}/approve and /reject → `Ok<ReviewDecision>`
- ADMIN, AAL2.
- The server rejects an approval from the proposer with 403 `FORBIDDEN`, details `{reason:"SELF_APPROVAL"}`.

### POST /api/v1/control/emergency-restrictions → 201 `Ok<EmergencyRestriction>`
- ADMIN, AAL2, justification required.
- It takes effect at once on every read, because the `api_*` views exclude what it restricts.
- Lifting a restriction is a REVIEW decision of type `ACTIVATE_POLICY_VERSION`, or a new restriction row with `active=false`, which is likewise ADMIN-only and audited.

## 7. Event Document and Notification (downstream Agents, not the web UI)

- The Event Document and Notification Outbox record follow `.scratch/gnda/event-document-contract.draft.md` exactly (contract 1.0.0, including the Q20 additions).
- JSON Schemas live in `contracts/event-document.schema.json` and `contracts/notification.schema.json` (GNDA-003).
- Future Agents read them through dedicated views and cursors, not through `/api/v1`. The web app shows outbox **monitoring** only (§5).

## 8. Synthetic fixtures

- `contracts/fixtures/` holds clearly labelled synthetic examples: `me.json`, `status.json`, `events.page1.json`, `event-detail.json`, `alerts.json`, `data-states.json`, `control-sources.page1.json`, `control-cycles.page1.json`, `control-ai-budget.json`.
- Every fixture sets `meta.synthetic=true`. Its `meta.data_state` is `"DEMO"`, except state-variant fixtures such as `events.stale.json` (`STALE`) used to test UI states. `synthetic=true` always forces the DEMO badge. Entity names are fictional, and URLs use the reserved domain `example.org`. No real publisher headline appears.
- The MockAdapter serves these, plus generated variations for the empty, stale and error cases.
