# GNDA system architecture

This describes the v1 architecture. Requirement IDs refer to `docs/FINAL-SPECIFICATION.md`, and items marked **(P)** are implementation suggestions, such as module layout and table names, that the owner may refine. Every architectural proposal was approved on 2026-12-16. Every component runs at ₹0 on free tiers.

## 1. Component view

```
 Publications (approved, registered endpoints only)          Gemini free tier (optional)
   RSS / Atom / EDGAR JSON / GDELT raw files                        ^  structured JSON only,
            | HTTPS, SSRF-guarded, polite                           |  permitted content only
            v                                                       |
 +--------------------------------------------------------------------------+
 | Python collector  (run-once CLI: `gnda cycle`)   Oracle Always Free  OR   |
 |   Windows Task Scheduler every 15 min  ---- holds writer LEASE ---------- |
 |  connectors -> identity/revisions -> relevance -> syndication -> grouping |
 |  -> entities/figures/time -> verification/priority -> AI (validated)      |
 |  -> Event Document + Notification Outbox (one txn) -> apply Review        |
 |     Decisions -> retention/archive -> Cycle Record + heartbeat            |
 +--------------------------------------------------------------------------+
            | psycopg, TLS, role gnda_collector (the ONLY domain writer)
            v
 +--------------------------------------------------------------------------+
 | Supabase Free Postgres (prod; separate dev project or local Postgres)    |
 |  domain tables (private schema `gnda`)   append-only: review_decisions,  |
 |  emergency_restrictions, audit_log   views `api_*` (permission-filtered, |
 |  restriction-filtered, screenshot-safe aware)   outbox + consumer cursors|
 |  Supabase Auth (invite-only, TOTP MFA)          table user_roles         |
 +--------------------------------------------------------------------------+
     ^ role gnda_dashboard (SELECT api_* only)      ^ role gnda_review_api (INSERT only)
     |                                               |
 +--------------------------------------------------------------------------+
 | Next.js app on Vercel Hobby  (web/)                                       |
 |  Route handlers /api/v1/*  -- server-only DB access, role + MFA checks    |
 |  DataAdapter: PostgresAdapter (real) | MockAdapter (synthetic, DEMO)      |
 |  Pages: Liquid Glass shell (5 tabs), Market News, Event modal, /control  |
 +--------------------------------------------------------------------------+
            ^ HTTPS, Supabase session cookie
         Browser (VIEWER / REVIEWER / ADMIN)

 GitHub Actions: CI only (lint, types, tests, scans, visual). Never collects (ADR-0007).
 Future Agents: read Event Documents + outbox via dedicated views/cursors (ADR-0014).
```

## 2. Python collector (`collector/`, owned by Nikunj)

Proposed package layout **(P)**:

| Module | Responsibility | Requirements |
|---|---|---|
| `gnda.cli` | `gnda cycle`, `gnda migrate-check`, `gnda backup`, `gnda registry snapshot` | R-RUN-01 |
| `gnda.runtime.lease`, `cycle` | Database lease, cycle orchestration, statuses, heartbeat, Cycle Record | R-RUN-02/03 |
| `gnda.net.fetch` | Safe HTTP: allow-list, DNS and IP validation, redirect policy, size and time limits, conditional GET, per-host concurrency, User-Agent, robots cache | R-SRC-08/09, R-SEC |
| `gnda.connectors.*` | `rss`, `atom`, `edgar`, `gdelt_raw`. A shared interface lets new sources plug in without core changes | R-SRC-* |
| `gnda.health` | Health states, Expected Cadence, silent feed, circuit breaker, Retry-After, gaps | R-SRC-08 |
| `gnda.articles` | URL normalisation, identity, revisions, language detection | R-ART-* |
| `gnda.relevance` | Deterministic filter, Filter Reasons, Pending Classification | R-REL-* |
| `gnda.grouping` | Syndication (MinHash/SimHash), candidates, TF-IDF scoring (scikit-learn), bands, Grouping Decisions | R-EVT-02..04 |
| `gnda.entities` | Registry access, resolution, Unresolved Mentions, Fiscal Calendars | R-ENT-*, R-FIG-02 |
| `gnda.figures` | The shared normalisation engine (Decimal) | R-FIG-01 |
| `gnda.timectx` | Timestamps, Indian Trading Calendar, Market Session Context | R-TIM-* |
| `gnda.verification`, `gnda.priority`, `gnda.taxonomy` | Deterministic status, tiers, Priority with reasons, classification | R-EVT-05, R-CLS-* |
| `gnda.ai` | Budget, cache, prompt builder (isolated content), Gemini client, six validators | R-AI-* |
| `gnda.publish` | Event versioning, Event Document builder and JSON Schema validation, outbox, tombstones | R-OUT-* |
| `gnda.reviews` | Applies approved Review Decisions and Emergency Restrictions, and writes audit entries | R-REV-* |
| `gnda.storage` | Retention, Evidence Archive (encrypted with a manifest), storage guardrails, encrypted backups | R-DB-03/04 |

Each cycle runs the stages in a fixed order:
1. acquire the lease;
2. load the active Emergency Restrictions;
3. apply approved Review Decisions;
4. run each eligible Connector, failures isolated;
5. process new Revisions through the pipeline;
6. run AI within budget;
7. publish Event Documents and outbox rows;
8. run retention and guardrails;
9. write the Cycle Record;
10. release the lease.

Every stage is idempotent.

## 3. PostgreSQL

**Roles (R-DB-02)**

| Role | Used by | Grants |
|---|---|---|
| `gnda_migrator` | migrations only (Nikunj) | DDL |
| `gnda_collector` | collector | Read and write on the `gnda` schema |
| `gnda_dashboard` | Next.js route handlers (read) | SELECT on `api_*` views only |
| `gnda_review_api` | Next.js route handlers (write) | INSERT on `review_decisions` and `emergency_restrictions` only, through a SECURITY DEFINER function that validates shape and role |

The `anon` and `authenticated` roles have **no** table grants; that's the deny-by-default rule. The browser never connects to Postgres.

**Core tables (P; final DDL in GNDA-005):**
- source_groups, publications, terms_reviews, connectors, connector_health, collection_gaps
- articles, article_revisions, article_routes, filtered_articles
- events, event_versions, event_evidence, event_links, event_facts, attributed_claims, event_entities, unresolved_mentions, grouping_decisions, contradictions
- entities, securities, entity_identifiers, entity_aliases, fiscal_calendars, reference_snapshots
- trading_calendar_entries
- event_documents, notification_outbox, consumer_cursors
- ai_budget_ledger, ai_cache
- cycle_records
- review_decisions, emergency_restrictions, audit_log, user_roles
- retention_jobs, archive_manifest, policy_versions

**`api_*` views:** these are the **only** read surface for the web app, and the shared contract.
- They apply the Permission Envelope (private_display), active Emergency Restrictions and Screenshot-Safe filtering, and compute Data State and freshness.
- They're defined in migrations by Nikunj, and any change needs Aaryan's review.

## 4. Event pipeline (data flow)

1. **Connector** fetches the feed, then parses it defensively with defusedxml, keeping only permitted fields.
2. **Article** is created or matched by canonical URL. A change produces a new Revision.
3. **Relevance** sorts it into relevant, filtered (with a reason) or pending classification.
4. **Syndication** clusters copies so they never count as independent.
5. **Grouping** picks candidates, scores them and assigns a band, which leads to attach, a new Event, or BORDERLINE handling (AI only if permitted).
6. **Entities, figures and time** run, and conflicting facts block a merge.
7. **Verification and Priority** run deterministically, with reasons.
8. **AI summary** runs only if permitted and within budget, and must pass validation. Otherwise the Event is SUMMARY_PENDING.
9. **Publish:** a new Event version, its Event Document (schema-validated) and its outbox rows go out in one transaction.

## 5. Gemini integration (ADR-0010)

- Models come from config: `LIGHT_MODEL` and `SUMMARY_MODEL`.
- The prompt puts system instructions in a separate field from the delimited, untrusted content.
- The response must be JSON matching the schema. The six validators run, one retry is allowed, then the Event becomes SUMMARY_PENDING.
- The budget ledger is persisted. A rate limit and an exhausted daily quota are treated differently.
- Results are cached by Event version, evidence hash, model and prompt.
- Gemini has no tools and no database access. CI uses mocks only.

## 6. Notification Outbox (ADR-0014)

- `notification_outbox(delivery_sequence identity, notification_id uuid, type, event_id, event_version, previous_version, reason, schema_version, created_at)`, inserted in the same transaction as `event_documents`.
- Commit order is safe because the single writer holds a database-enforced lease with a fencing token, and every write transaction locks and checks it (R-OUT-03).
- Consumers keep `consumer_cursors`. The Control Centre monitors lag, failures and retention.

## 7. Next.js frontend (`web/`, owned by Aaryan)

- App Router, TypeScript strict. The CSS is ported from the reference: its variables, glass styles and components. Inter is self-hosted (OFL).
- `web/lib/data/adapter.ts` defines the `DataAdapter` interface, which is typed from `contracts/`.
  - `MockAdapter` reads synthetic fixtures from `web/fixtures/` and always returns `meta.data_state = "DEMO"`.
  - `PostgresAdapter` queries `api_*` views server-side.
  - `GNDA_DATA_SOURCE=mock|postgres` selects the adapter. Production refuses `mock` unless `PUBLIC_DEMO=true`.
- Route handlers under `/api/v1` implement `docs/API-CONTRACTS.md`. They verify the Supabase session, load the role from `user_roles` through `api_me`, require AAL2 for privileged routes, and return the error envelope.
- Pages:
  - `/login`
  - `/` (the shell with five tabs; Market News is GNDA)
  - Event Detail modal (`?event=<id>`)
  - `/control/[section]` (10 sections)
- Security headers include a strict CSP. There's no `dangerouslySetInnerHTML` for content, external links use `rel="noopener noreferrer"`, and CSRF is handled by same-site cookies plus an origin check on POST.

## 8. Authentication and authorization

| Step | Mechanism |
|---|---|
| Identity | Supabase Auth, invite-only (signup disabled). Email + password plus TOTP |
| Role | `user_roles(user_id, role, granted_by_decision)`, read through `api_me` |
| Enforcement | Every route handler checks the role. Privileged writes require `aal2`. The DB roles give a second layer of enforcement |
| Role change | Only through a USER_ROLE_CHANGE Review Decision approved by a different ADMIN and applied by the collector. Both initial ADMINs are created in one audited `gnda bootstrap-admins` transaction (exactly two distinct users), which refuses to run once any ADMIN exists (R-AUTH-03) |
| Account recovery | An MFA reset for privileged users needs an ADMIN_ACCOUNT_RECOVERY decision approved by a different ADMIN. No self-approval: proposer, approver and affected user all differ. Sessions are revoked and MFA re-enrolled. Break-glass procedure for losing both ADMINs (R-AUTH-04) |

## 9. Human Review API and Agent Control Centre

- `POST /api/v1/control/review-decisions` → `gnda_review_api.submit_review_decision(...)`, which only inserts. Approvals are separate inserts that reference a proposal, and approving your own proposal is rejected both in SQL and by the collector.
- The collector applies approved decisions in its next cycle (R-REV-01).
- An Emergency Restriction is an insert that every `api_*` view honours immediately (R-REV-03).
- The ten `/control` sections are:
  - Intelligence Overview
  - Source Coverage
  - Agent Operations
  - Collection Cycle Records
  - AI Budget
  - Human Review Centre
  - Entity Master Registry
  - Notification Outbox
  - Admin Configuration
  - Audit History

## 10. Deployment

| Environment | Database | Collector | Web |
|---|---|---|---|
| local dev | local Postgres (Docker or native) or the Supabase dev project | `uv run gnda cycle` against the fixture server | `pnpm -C web dev` with `mock` or the dev database |
| CI | disposable Postgres service container | tests only, fixture server | build, unit, e2e and visual tests on mocks |
| prod | Supabase prod project | Oracle VM (systemd timer) or Windows Task Scheduler | Vercel Hobby (env vars hold only the dashboard and review_api role credentials and the Supabase URL and anon key) |

- A production deploy needs both developers to agree, recorded in `handoff/INTEGRATION-STATUS.md`.
- Only one production collector may run. The lease enforces this, and the host is documented.
