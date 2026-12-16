# GNDA implementation tracker (authoritative)

**Conventions** are in `docs/agents/issue-tracker.md`. Branches: **N** = `Nikunj-Kalariya` (Nikunj Kalariya: backend, DB, AI, financial intelligence) and **A** = `Aaryan-Parmar` (Aaryan Parmar: frontend, Liquid Glass UI, frontend integration). Work merges to `main` through a PR.

**Every ticket's Definition of Done:**
- The acceptance criteria are met.
- Tests are written and passing, with the actual run recorded.
- Gates G1–G7 pass (ADR-0020).
- No secrets or restricted content.
- The docs and the handoff file are updated.
- Known limitations are written down.

**Requirement IDs** refer to `docs/FINAL-SPECIFICATION.md`. Status values: Impl `TODO | IN_PROGRESS | IN_REVIEW | DONE | BLOCKED | DEFERRED`; Test `NOT_STARTED | WRITTEN | PASSING (date, cmd) | FAILING | NOT_YET_MEASURED`.

**Day plan (IST):**
- D0 = 16 Dec evening.
- D1 = 17 Dec.
- D2 = 18 Dec.
- D3 = 19 Dec.
- D4 = 20 Dec. Code freeze at 18:00, release by 23:59.

---

## M0: Foundations (D0–D1)

### GNDA-001: Repository hygiene baseline
- Milestone: M0 · Owner: Nikunj · Branch: N · Depends on: H-09 · Day: D0
- Description:
  - `.gitignore`, `.gitattributes`, `.env.example` (placeholders only).
  - Gitleaks config and pre-commit hook.
  - PR template carrying the G1–G7 merge checklist.
  - `CODEOWNERS` (advisory).
  - Root README.
  - Establish the shared context baseline on `main`.
- Acceptance criteria:
  - `gitleaks detect` is clean.
  - No `.env`, key or restricted file is tracked.
  - The PR template lists G1–G7.
  - The reference HTML hash still matches.
- Implementation status: DONE 2026-12-16 (baseline on main; `.pre-commit-config.yaml` with `gitleaks-system` + ruff; each developer runs `uv run pre-commit install` after installing gitleaks, H-10) · Test status: PASSING (2026-12-16, `gitleaks dir .` and `gitleaks git .`: no leaks) · Blockers: none

### GNDA-002: CI workflows (Python and security)
- Milestone: M0 · Owner: Nikunj · Branch: N · Depends on: GNDA-001, GNDA-004 · Day: D1
- Description:
  - `ci-python.yml`: ruff, mypy, pytest with a Postgres service container, coverage report.
  - `security.yml`: gitleaks, pip-audit, npm audit.
  - Actions pinned to commit SHAs, minimum permissions, concurrency groups and path filters.
- Acceptance criteria:
  - A green run on `main`.
  - Workflows never use production secrets.
  - Coverage of domain modules is reported.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-003: Freeze contracts as JSON Schemas (shared)
- Milestone: M0 · Owner: Nikunj (Aaryan must approve) · Branch: N · Depends on: GNDA-001 · Day: D1 morning
- Description:
  - Turn `docs/API-CONTRACTS.md` and the Event Document and notification contract into JSON Schema 2020-12 files under `contracts/`, including the per-type payload schemas for review decisions.
  - A test validates every `contracts/fixtures/*.json` against its schema.
  - Generate TypeScript types into `contracts/ts/` for the web app.
- Acceptance criteria:
  - All fixtures validate.
  - The schemas match the doc exactly, and any change bumps the contract version.
  - Aaryan has approved the PR.
- Implementation status: IN_REVIEW 2026-12-16 (`contracts/api.schema.json` with 36 types, `event-document.schema.json`, `notification.schema.json`, synthetic examples; contract 1.1.0. TypeScript generation moved to GNDA-013 in `web/`) · Test status: PASSING (2026-12-16, `uv run pytest`: 43 passed: 12 fixtures valid incl. date-time formats, 7 drift cases rejected, 11 never-LIVE checks, downstream examples valid, unknown optional fields and Event Types tolerated) · Blockers: Aaryan's approval of the PR
- Requirements: R-OUT-01, R-UI-08

### GNDA-004: Python project scaffold and config guard
- Milestone: M0 · Owner: Nikunj · Branch: N · Depends on: GNDA-001 · Day: D1
- Description:
  - `pyproject.toml` with uv and a lockfile.
  - `collector/gnda` package, `gnda` CLI entry point, structured logging that redacts secrets, settings loaded from the environment.
  - **An environment guard so tests can never connect to production.**
- Acceptance criteria:
  - `uv run pytest` runs.
  - Pointing a test at a production DSN fails it.
  - ruff and mypy are clean.
- Implementation status: DONE 2026-12-16 (`pyproject.toml` + `uv.lock`, `collector/gnda` package, `gnda` CLI, `gnda.settings` with test/production guards and DSN redaction) · Test status: PASSING (2026-12-16, `uv run pytest`: 7 passed; `gnda/settings.py` 100% line+branch; ruff, ruff format, mypy --strict clean) · Blockers: none. Note: structured logging lands with the cycle runner (GNDA-022) and reuses `redact_dsn`

### GNDA-005: Database schema v1, roles and migrations
- Milestone: M0 · Owner: Nikunj · Branch: N · Depends on: GNDA-004 · Day: D1
- Description:
  - SQL migrations for every core table in SYSTEM-ARCHITECTURE §3.
  - Roles `gnda_migrator`, `gnda_collector`, `gnda_dashboard` and `gnda_review_api`. Deny by default; `anon` and `authenticated` get no grants.
  - `user_roles`.
  - Append-only triggers on `review_decisions`, `audit_log` and `emergency_restrictions`.
  - A migration runner that builds the database from empty.
- Acceptance criteria:
  - Migrations apply to an empty Postgres in CI.
  - Role-permission tests prove the dashboard can't read base tables and the review API can't update.
  - An append-only violation is rejected.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-DB-01/02, R-RUN-05

### GNDA-006: Source Registry seed (60 Source Groups)
- Milestone: M0 · Owner: Nikunj · Branch: N · Depends on: GNDA-005, H-03 (partial) · Day: D1
- Description:
  - A seed of the 60 Source Groups (35 international, 5 Indian, 20 official). Groups the team hasn't named yet become `PLANNED` placeholders.
  - The Publications found in the research, all with a provisional Access Level and **DISABLED**.
  - Terms Review records.
  - The Q20 fields: date convention and time zone.
- Acceptance criteria:
  - The counts come from records.
  - Nothing is enabled without an APPROVED Terms Review and, where required, a second approval.
  - The seed contains no invented members.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: H-03 for full naming
- Requirements: R-SRC-01/02/03/07

### GNDA-007: Versioned policy files and loader
- Milestone: M0 · Owner: Nikunj · Branch: N · Depends on: GNDA-004 · Day: D1
- Description:
  - `config/policies/`: taxonomy v1 (from the draft), Priority Policy, Grouping Policy, Normalisation Policy, Connector defaults, AI Budget and freshness thresholds.
  - A validated loader that records each policy version.
- Acceptance criteria:
  - Invalid configs fail to load.
  - Each version is recorded in `policy_versions`.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-008: Synthetic fixture HTTP server
- Milestone: M0 · Owner: Nikunj · Branch: N · Depends on: GNDA-004 · Day: D1
- Description:
  - A local HTTP server serving labelled synthetic RSS, Atom, EDGAR-like JSON and GDELT-like files.
  - Scenario switches for all of Q17's failure cases: 429 with Retry-After, 403, frozen feed, redirects, malformed XML, XXE, a flood, slow responses and so on.
- Acceptance criteria:
  - Every scenario can be reached from pytest.
  - Every fixture is synthetic and labelled.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-010: Next.js scaffold, web CI and security headers
- Milestone: M0 · Owner: Aaryan · Branch: A · Depends on: GNDA-001 (can start locally on D0) · Day: D0–D1
- Description:
  - `web/`: Next.js App Router, TypeScript strict, pnpm with a lockfile, ESLint and Prettier, Vitest and Testing Library, Playwright.
  - `ci-web.yml`.
  - Self-hosted Inter (OFL).
  - CSP and secure headers.
  - `web/.env.example`.
- Acceptance criteria:
  - lint, typecheck, test and build all pass in CI.
  - The CSP blocks inline scripts.
  - No Google Fonts request at runtime.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-011: Reference visual baselines
- Milestone: M0 · Owner: Aaryan · Branch: A · Depends on: GNDA-010 · Day: D1
- Description:
  - Playwright captures the reference HTML: every one of the 5 tabs, plus the modal, at 1440, 1024 and 390 px.
  - Browser version, DPR, fonts and reduced motion are fixed.
  - Baselines are stored under `web/tests/visual/reference/`.
- Acceptance criteria:
  - Re-running the capture produces identical images.
  - The reference file is unchanged.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-QA (visual)

### GNDA-012: Liquid Glass shell port
- Milestone: M0/M1 · Owner: Aaryan · Branch: A · Depends on: GNDA-011 · Day: D1–D2
- Description:
  - Port the reference CSS and components into React: ticker, navbar, hero and KPI pills, privacy toggle, segmented tabs, all 5 tabs, sidebar cards, Take Action modal (demo only), toast, and the 1080 and 680 px breakpoints.
  - Fix the prototype defects: the Watchlist and Portfolio navigation mapping, unescaped innerHTML, ARIA roles on tabs.
  - GFAC brand. A Data State badge on every future-Agent component, and **no "Live" wording on demo data**.
- Acceptance criteria:
  - Visual diffs against the baseline stay within tolerance, except the approved deviations (brand, badges, wording) recorded in H-13.
  - Every control works.
  - axe reports no serious violations.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: H-13 (deviation approval)
- Requirements: R-UI-01/02

### GNDA-013: DataAdapter and MockAdapter
- Milestone: M0 · Owner: Aaryan · Branch: A · Depends on: GNDA-010 (types from GNDA-003 when ready) · Day: D1
- Description:
  - `web/lib/data/`: the typed `DataAdapter` interface from API-CONTRACTS.
  - A `MockAdapter` that serves `contracts/fixtures` plus generated empty, stale and error variants.
  - `GNDA_DATA_SOURCE` selects the adapter, with a production guard.
  - Generate the TypeScript types into `web/` from `contracts/api.schema.json` with a pinned dev dependency (moved here from GNDA-003). Never hand-copy them.
- Acceptance criteria:
  - Every mock response has `synthetic: true` and `DEMO`.
  - A production build refuses `mock` unless `PUBLIC_DEMO` is set.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-UI-09

## M1: Walking skeleton (D1–D2)

### GNDA-020: Article identity and revisions (TDD)
- Milestone: M1 · Owner: Nikunj · Branch: N · Depends on: GNDA-005 · Day: D1
- Description: URL normalisation, canonical identity, AMP handling, feed-scoped GUIDs, collection routes, immutable revisions and language detection.
- Acceptance criteria:
  - Property test: normalisation is idempotent.
  - The same Article arriving by two routes is stored once.
  - A changed headline creates a new revision.
  - At least 90% coverage.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-ART-*

### GNDA-021: Safe fetch and the RSS/Atom Connector framework
- Milestone: M1 · Owner: Nikunj · Branch: N · Depends on: GNDA-008, GNDA-020 · Day: D1–D2
- Description:
  - Allow-listed fetch with an SSRF guard (resolved-IP checks, redirect re-validation), size and time limits, conditional GET, one concurrent request per host, a truthful User-Agent and a robots cache.
  - defusedxml parsing.
  - The Connector interface, gated by the registry so only approved and enabled sources run.
- Acceptance criteria:
  - SSRF, XXE, oversized-response and redirect tests pass.
  - Disabled Publications are never fetched.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-SRC-08/09, R-SEC

### GNDA-022: Collection Cycle runner, lease and Cycle Records
- Milestone: M1 · Owner: Nikunj · Branch: N · Depends on: GNDA-021 · Day: D2
- Description: `gnda cycle`: lease, stage orchestration, isolated Connector failures, SUCCESS/PARTIAL/FAILED/SKIPPED status, heartbeat, Cycle Record, missed-schedule detection.
- Acceptance criteria:
  - Two concurrent runs leave one of them SKIPPED.
  - A process killed mid-run recovers.
  - Re-running produces no duplicates.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-RUN-01..03

### GNDA-023: Deterministic relevance filter (TDD)
- Milestone: M1 · Owner: Nikunj · Branch: N · Depends on: GNDA-007, GNDA-020 · Day: D2
- Description: Relevance Channels and dictionaries, the 9 Filter Reasons, Pending Classification, and Official Sources never discarded.
- Acceptance criteria:
  - Every reason code is tested.
  - Without AI, ambiguous items end up PENDING, never dropped.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-REL-*

### GNDA-024: Grouping v1 (candidates, scoring, bands, decisions) (TDD)
- Milestone: M1 · Owner: Nikunj · Branch: N · Depends on: GNDA-023 · Day: D2
- Description:
  - Candidate narrowing, TF-IDF plus rule scoring, AUTO_ATTACH/BORDERLINE/NEW_EVENT, Grouping Decision records, stable ordering, Open Event Windows.
  - A basic conflicting-fact block; the full figure engine arrives in GNDA-041.
- Acceptance criteria:
  - Separate occurrences are never merged on the synthetic set.
  - Every decision is explainable.
  - Results are deterministic.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-EVT-01/03/04

### GNDA-025: Verification Status, Credibility Tier and Priority (TDD)
- Milestone: M1 · Owner: Nikunj · Branch: N · Depends on: GNDA-024 · Day: D2
- Description: The Q3/Q9 status rules and the Priority Policy with stored reasons.
- Acceptance criteria:
  - Property tests cover these invariants: Tier 4 alone is never above SINGLE_SOURCE; syndication never inflates the status; DISPUTED overrides the others; the same inputs give the same Priority.
  - At least 90% coverage.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-EVT-05/06, R-CLS-01/02

### GNDA-026: Event versioning, Event Documents and the transactional outbox (TDD)
- Milestone: M1 · Owner: Nikunj · Branch: N · Depends on: GNDA-025, GNDA-003 · Day: D2
- Description:
  - Event versions, the Event Document builder validated against the schema, and outbox rows in the same transaction.
  - The R-OUT-04 correction mapping and the tombstone model.
  - A simulated consumer to exercise them.
- Acceptance criteria:
  - The Event Document and its outbox rows commit atomically.
  - The simulated consumer survives duplicates and downtime.
  - Every document is schema-valid.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-OUT-01..06

### GNDA-027: Gemini integration with validators (mocked in CI)
- Milestone: M1 · Owner: Nikunj · Branch: N · Depends on: GNDA-026 · Day: D3
- Description: Budget ledger, cache, isolated prompt builder, client configured by `LIGHT_MODEL` and `SUMMARY_MODEL`, the six validators, one retry, SUMMARY_PENDING, and the permission gate.
- Acceptance criteria:
  - Every adversarial mock is rejected.
  - Content without AI permission is never sent.
  - An exhausted quota stops AI without stopping the cycle.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: H-04 (live use only)
- Requirements: R-AI-*

### GNDA-028: `api_*` views and the review submission function (shared contract)
- Milestone: M1 · Owner: Nikunj (Aaryan must approve) · Branch: N · Depends on: GNDA-026 · Day: D2
- Description:
  - Views for every API-CONTRACTS read shape, applying the Permission Envelope, Emergency Restrictions, Screenshot-Safe filtering and Data State.
  - `submit_review_decision()` and `submit_emergency_restriction()`, which validate shape, role, AAL and self-approval.
- Acceptance criteria:
  - A contract test checks the view columns against the schemas.
  - Restricted fields come back null and are listed.
  - A self-approval is rejected.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-UI-08, R-REV-02/03, R-OUT-06

### GNDA-029: Official Open Connectors activation
- Milestone: M1 · Owner: Nikunj · Branch: N · Depends on: GNDA-022, H-01 · Day: D3
- Description:
  - Activate the official Publications whose Terms Review is APPROVED: the candidates are the Fed, ECB, PIB, RBI, SEBI and SEC EDGAR, with EDGAR's fair-access User-Agent.
  - Write a Connector test for each against synthetic fixtures.
- Acceptance criteria:
  - Only approved sources are enabled, each with a second approval.
  - The first real cycle produces Events, recorded in INTEGRATION-STATUS.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: **H-01**

### GNDA-030: Collector deployment (local scheduler plus Supabase prod)
- Milestone: M1 · Owner: Nikunj · Branch: N · Depends on: GNDA-022, H-02 · Day: D3
- Description: Windows Task Scheduler every 15 minutes (with an Oracle systemd timer as an alternative once H-07 is done), the production env file kept outside the repo, a non-admin service account, and the runbook.
- Acceptance criteria:
  - Cycles run on schedule for at least 2 hours, as shown in the Cycle Records.
  - The heartbeat is visible.
  - Its 24/7 limitation is documented.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: H-02

### GNDA-031: Auth UI and session (Liquid Glass login, MFA)
- Milestone: M1 · Owner: Aaryan · Branch: A · Depends on: GNDA-012 · Day: D2
- Description:
  - A `/login` page in the reference style, Supabase Auth through `@supabase/ssr`, and middleware that protects every route.
  - TOTP enrolment and challenge.
  - `/api/v1/me`.
  - Signup UI disabled.
- Acceptance criteria:
  - A signed-out user is redirected.
  - A REVIEWER without AAL2 can't POST.
  - E2E tests run per role against mocks or the dev Supabase project.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: H-02 (dev Supabase project for real auth)
- Requirements: R-AUTH-01/02

### GNDA-032: `/api/v1` route handlers
- Milestone: M1 · Owner: Aaryan · Branch: A · Depends on: GNDA-013 · Day: D2
- Description:
  - Every GET and POST in API-CONTRACTS, running on the adapter.
  - Role and AAL checks, the error envelope, cursor pagination, same-origin checks on POST, rate limits.
- Acceptance criteria:
  - Contract tests check responses against the schemas.
  - Forbidden roles get 403.
  - No domain-rule logic in TypeScript.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-033: Market News tab (Event feed)
- Milestone: M1 · Owner: Aaryan · Branch: A · Depends on: GNDA-012, GNDA-032 · Day: D2
- Description:
  - `trade-row` Event cards and `filter-chip` filters: Category, Event Type, Priority, Verification, Entity, Publication, date and session.
  - Load More, notices, and the loading, empty, stale, demo, unavailable and error states.
- Acceptance criteria:
  - Visual regression passes.
  - The filters map to query parameters.
  - Priority never uses impact wording.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-UI-03/06

### GNDA-034: Event Detail modal
- Milestone: M1 · Owner: Aaryan · Branch: A · Depends on: GNDA-033 · Day: D2
- Description: Built on `modal-card` with every EventDetail field, a "withheld: licence" marker for restricted fields, version history, IST and source timestamps, figures in Indian number grouping, and null shown as "unavailable".
- Acceptance criteria:
  - Keyboard and focus are trapped correctly.
  - Links carry `rel="noopener noreferrer"`.
  - No `dangerouslySetInnerHTML`.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-UI-04

### GNDA-035: Footer strip and bell panel
- Milestone: M1 · Owner: Aaryan · Branch: A · Depends on: GNDA-033 · Day: D2
- Description: The footer shows the top three Events from `/events/top`. The bell is an in-app glass panel fed by `/alerts`.
- Acceptance criteria: The ordering is correct, each item opens its modal, and visual regression passes.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-UI-05

### GNDA-036: PostgresAdapter integration
- Milestone: M1 · Owner: Aaryan (Nikunj reviews) · Branch: A · Depends on: GNDA-028, GNDA-032 · Day: D3
- Description: The PostgresAdapter connects server-side with the `gnda_dashboard` and `gnda_review_api` roles and maps view columns to the contract types.
- Acceptance criteria:
  - The integration test against the dev database returns contract-valid JSON.
  - The UI shows LIVE or STALE taken from the database, never DEMO.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: H-02

### GNDA-037: Vercel deployment
- Milestone: M1 · Owner: Aaryan · Branch: A (deploys `main`) · Depends on: GNDA-036, H-05 · Day: D3
- Description: A Vercel Hobby project, env vars set server-side only, a production build with the `postgres` adapter, and the security headers verified.
- Acceptance criteria:
  - The deployed app requires login.
  - No secret in the client bundle, checked by grepping the build.
  - Both developers have approved, recorded in INTEGRATION-STATUS.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: H-05

## M2: Media and grouping depth (D3)

### GNDA-040: Syndication and independence detection (TDD)
- Milestone: M2 · Owner: Nikunj · Branch: N · Depends on: GNDA-024 · Day: D3
- Description: MinHash/SimHash, wire credits and Media Owner rules.
- Acceptance criteria: Syndicated copies never raise the independent-origin count, and the synthetic syndication fixtures pass.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-EVT-02

### GNDA-042: Connector health, cadence, circuit breaker and gaps
- Milestone: M2 · Owner: Nikunj · Branch: N · Depends on: GNDA-022 · Day: D3
- Description: The six health states, Expected Cadence and silent-feed detection, a persisted breaker, Retry-After, BLOCKED handling that opens a review, gap records, flood limits.
- Acceptance criteria:
  - All of Q17's failure fixtures pass.
  - The breaker survives a restart.
  - A frozen feed is never HEALTHY.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-SRC-08

### GNDA-043: Headline-and-Link media Connectors
- Milestone: M2 · Owner: Nikunj · Branch: N · Depends on: GNDA-042, H-01 · Day: D3
- Description: Enable the media Publications whose Terms Review is approved. AI processing is off by default for them.
- Acceptance criteria: Only approved Publications are enabled, and none of their content reaches Gemini.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: **H-01**

### GNDA-044: Grouping depth (BORDERLINE AI, window reopening, merge and split)
- Milestone: M2 · Owner: Nikunj · Branch: N · Depends on: GNDA-027, GNDA-040 · Day: D3
- Description: BORDERLINE goes to AI only when every piece of evidence permits it. Controlled reopening of a closed window. Merge and split with tombstones.
- Acceptance criteria: Conflicting facts block a merge, and a tombstone is traceable.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-045: Control: Source Coverage section
- Milestone: M2 · Owner: Aaryan · Branch: A · Depends on: GNDA-050 · Day: D3
- Description: The coverage counts and a `SourceRow` table with a detail view, in the glass design.
- Acceptance criteria: Every count comes from the API, never hardcoded, and the health states are visually distinct.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

## M3: Entities, figures, time (D3–D4)

### GNDA-041: Financial Figure Normalisation Engine (TDD)
- Milestone: M3 · Owner: Nikunj · Branch: N · Depends on: GNDA-004 · Day: D3
- Description: The full A4 policy, using Decimal, with the five comparison outcomes. It is wired into the grouping conflict check and the AI figure validator.
- Acceptance criteria:
  - All A4 test cases pass, among them lakh and crore, bps and percentage points, and percent versus percentage points.
  - At least 90% coverage.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-FIG-01

### GNDA-046: Entity Master Registry seed and snapshot pipeline
- Milestone: M3 · Owner: Nikunj · Branch: N · Depends on: GNDA-005 · Day: D3–D4
- Description:
  - A compliant import of GLEIF, Wikidata, SEC and CLDR subsets into a reviewable snapshot and diff, with provenance on every field.
  - Seed about 200–300 Companies plus institutions, indices, commodities and currencies.
- Acceptance criteria:
  - Every field has provenance.
  - A material change needs approval.
  - Nothing comes from restricted datasets.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: H-15 (licence re-check)
- Requirements: R-ENT-01/03

### GNDA-047: Entity resolution and Unresolved Mentions (TDD)
- Milestone: M3 · Owner: Nikunj · Branch: N · Depends on: GNDA-046 · Day: D4
- Description: The resolution order from Q12, Entity roles, Unresolved Mentions.
- Acceptance criteria: An ambiguous mention stays unresolved, and identical tickers on different exchanges are never merged.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-ENT-02

### GNDA-048: Fiscal Calendars, timestamps and Market Session Context (TDD)
- Milestone: M3 · Owner: Nikunj · Branch: N · Depends on: GNDA-007, H-06 · Day: D3–D4
- Description:
  - Period resolution from verified Fiscal Calendars.
  - The five timestamp kinds and Publication date conventions.
  - The session engine with its 8 states, plus the next regular opening.
- Acceptance criteria:
  - The A5 boundary, DST and holiday tests pass.
  - A date-only Event is never classified intraday.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: H-06 (calendar data; the code can use synthetic calendar data until then)
- Requirements: R-FIG-02, R-TIM-*

### GNDA-049: Entity Registry section and session and figure display
- Milestone: M3 · Owner: Aaryan · Branch: A · Depends on: GNDA-050 · Day: D4
- Description: The `/control` Entity Master Registry section with registry coverage, plus the session filter chips and the figure, period and session blocks in the modal.
- Acceptance criteria: INR shows in Indian grouping, unavailable values never show as zero, and session context is never shown as a market signal.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

## M4: Control Centre and human review (D3–D4)

### GNDA-050: `/control` shell, status strip and section routing
- Milestone: M4 · Owner: Aaryan · Branch: A · Depends on: GNDA-031, GNDA-032 · Day: D3
- Description: The `/control/[section]` route with pill tabs for the 10 sections, access per role, the operations status strip, and entry from the profile menu.
- Acceptance criteria: A VIEWER can't see the audit or config sections, the design matches the reference language, and the main dashboard is unchanged.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-UI-07

### GNDA-051: Control: Overview, Operations, Cycle Records and AI Budget sections
- Milestone: M4 · Owner: Aaryan · Branch: A · Depends on: GNDA-050 · Day: D3–D4
- Description: Four read-only sections, plus a quality-report panel that shows NOT_YET_MEASURED where nothing has been measured.
- Acceptance criteria: No hardcoded metric, and every UI state is handled.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-052: Control: Human Review Centre
- Milestone: M4 · Owner: Aaryan · Branch: A · Depends on: GNDA-050 · Day: D4
- Description: Review queues, a decision form with justification for each type, an approve and reject flow, and the "applied in the next cycle" notice.
- Acceptance criteria:
  - The self-approval button is hidden, and the server rejects self-approval too.
  - An AAL2 prompt appears.
  - The idempotency key is sent.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-REV-01/02

### GNDA-053: Control: Outbox, Admin Configuration and Audit History sections
- Milestone: M4 · Owner: Aaryan · Branch: A · Depends on: GNDA-050 · Day: D4
- Description: Outbox monitoring, policy versions, the emergency-restriction form (ADMIN), users and roles (ADMIN, read-only apart from proposing USER_ROLE_CHANGE), and paginated audit history.
- Acceptance criteria: Only ADMIN gets the write controls, and every write is audited.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-054: Review Decision application and Emergency Restriction enforcement
- Milestone: M4 · Owner: Nikunj · Branch: N · Depends on: GNDA-026, GNDA-028 · Day: D3–D4
- Description:
  - The collector applies APPROVED decisions under the lease after re-checking version, permissions and evidence, then writes new Event versions, outbox rows and an audit entry.
  - It checks restrictions before every fetch and AI call.
  - Both initial ADMINs are set together by `gnda bootstrap-admins`: one transaction, exactly two distinct users, refuses once any ADMIN exists, audited.
  - ADMIN_ACCOUNT_RECOVERY is applied with the no-self-approval rule (proposer, approver and affected user all differ).
- Acceptance criteria:
  - Bootstrapping with fewer or more than two users, or duplicate users, or with an ADMIN already present, fails and changes nothing.
  - A self-approved recovery or role change is rejected.
  - A stale `target_version` ends in FAILED_REVALIDATION.
  - An interrupted application recovers.
  - A restriction blocks the next fetch.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-REV-*, R-AUTH-03

## M5: Hardening and release (D4)

### GNDA-060: GDELT raw discovery and backfill
- Milestone: M5 · Owner: Nikunj · Branch: N · Depends on: GNDA-042 · Day: D4
- Description: Process the 15-minute raw files with checkpoints. Discovery only: metadata and links. Unknown domains default to Tier 4.
- Acceptance criteria: No duplicates on replay, and gaps are recorded.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-061: Retention, Evidence Archive, guardrails and encrypted backups
- Milestone: M5 · Owner: Nikunj · Branch: N · Depends on: GNDA-030, H-12 · Day: D4
- Description: Retention jobs, an encrypted archive with a manifest, storage guardrails at 70, 85 and 95%, and a nightly pg_dump encrypted with the public key.
- Acceptance criteria:
  - A restore test into an isolated database succeeds.
  - Cited evidence is never deleted silently.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: H-12

### GNDA-062: Evaluation harness and gold-set tooling
- Milestone: M5 · Owner: Nikunj · Branch: N · Depends on: GNDA-044 · Day: D4
- Description:
  - Evaluation scripts for precision, recall, F1, false merges and false splits.
  - A synthetic subset in CI.
  - The private real-data run happens outside Git.
- Acceptance criteria: The report shows NOT_YET_MEASURED unless at least 200 labelled pairs exist (H-11).
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: H-11
- Requirements: R-EVT-07

### GNDA-063: Backend security and resource test suite
- Milestone: M5 · Owner: Nikunj · Branch: N · Depends on: GNDA-028 · Day: D4
- Description: The Q18 backend tests (unauthorised reads and writes, escalation, leakage, injection) and resource profiling covering RAM, CPU and cycle duration.
- Acceptance criteria: All pass, and the measured numbers are recorded in the quality report.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-064: Screenshot-Safe Mode (UI and routing)
- Milestone: M5 · Owner: Aaryan · Branch: A · Depends on: GNDA-028, GNDA-036 · Day: D4
- Description: A read-only mode, using the server-filtered views with `screenshot_safe=true`. No CSS-only hiding.
- Acceptance criteria: Restricted fields are absent from the HTTP responses, checked with a test, and the mode can't write anything.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none
- Requirements: R-UI-10

### GNDA-065: Full frontend E2E, visual, accessibility and security suite
- Milestone: M5 · Owner: Aaryan · Branch: A · Depends on: GNDA-053 · Day: D4
- Description: Playwright E2E per role, visual tests for every tab and new surface at three widths, axe checks, header and CSP tests, and a bundle secret scan.
- Acceptance criteria: Everything is green, or each failure is documented in the quality report.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-066: Release quality report and final verification
- Milestone: M5 · Owner: Nikunj (integration), with Aaryan contributing · Branch: N · Depends on: all · Day: D4, 18:00–23:59
- Description: A versioned report covering test counts, coverage, scans, schema compatibility, visual results, quality metrics, resources, limitations and unmeasured targets. Screenshot-safe screenshots are captured.
- Acceptance criteria:
  - Every number comes from an actual run.
  - Unachieved criteria are listed.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: none

### GNDA-067: Oracle Always Free collector host (optional)
- Milestone: M5 · Owner: Nikunj · Branch: N · Depends on: GNDA-030, H-07 · Day: D4
- Description: A hardened Linux host and a systemd timer, with the Windows scheduler switched off afterwards so only one collector runs.
- Acceptance criteria: The Q18 host-hardening checklist is complete, and the cycles show the new host.
- Implementation status: TODO · Test status: NOT_STARTED · Blockers: **H-07**

---

## Human (non-code) tasks

### H-01: Terms Reviews, official sources first
- Owner: Nikunj (Aaryan is the second approver) · Day: start D0
- Description: Read the terms for the Fed, ECB, PIB, RBI, SEBI, SEC EDGAR, EIA, the selected media and GDELT. Record the outcome, terms URL and permitted fields in the registry.
- Acceptance criteria: Every enabled Publication has an APPROVED review and a second approval.
- Status: TODO · Blocks: GNDA-029, GNDA-043

### H-02: Create Supabase dev and prod projects and DB role credentials
- Owner: Nikunj · Day: D0–D1
- Description: Create both projects and configure invite-only Auth with signup disabled. Each developer gets their own dev credentials, shared through a private channel and never through Git.
- Status: TODO · Blocks: GNDA-030, -031 (real auth), -036

### H-03: Name the 60 Source Groups (35/5/20)
- Owner: Nikunj (Aaryan reviews)
- Status: TODO · Blocks: completing GNDA-006

### H-04: Gemini API key
- Owner: Nikunj · Description: The key holder must be 18 or older and accept Google's terms personally. Live summaries only.
- Status: TODO

### H-05: Vercel account and project
- Owner: Aaryan
- Status: TODO · Blocks: GNDA-037

### H-06: Indian Trading Calendar 2026–2027
- Owner: Aaryan · Description: Enter holidays and session times from the official exchange circulars, each with its source reference and verification date.
- Status: TODO · Blocks: real next-opening values in GNDA-048

### H-07: Oracle Always Free sign-up (optional)
- Owner: Nikunj
- Status: TODO

### H-08: NSE (and optionally Bloomberg) academic permission emails
- Owner: Nikunj · Note: a reply is not expected before the deadline. NSE stays disabled.
- Status: TODO

### H-09: GitHub access
- Owner: Nikunj · Description: Confirm Aaryan has collaborator access, and that the repository visibility complies with ADR-0019.
- Status: DONE (2026-12-16: aaryankumarp-hash is a collaborator; repository private)

### H-10: Install Gitleaks on both machines
- Owner: both
- Status: TODO

### H-11: Gold-set labelling, at least 200 pairs, two reviewers
- Owner: both · Description: Only once real data exists, and only in private.
- Status: TODO

### H-12: Backup key pair; private key kept offline with ADMIN
- Owner: Nikunj
- Status: TODO

### H-13: Approve visual deviations from the reference
- Owner: Nikunj (product owner) · Description: The GFAC brand, Data State badges, removal of "Live" wording, the GNDA Market News cards and the prototype fixes.
- Status: TODO

### H-14: Decide repository visibility
- Owner: Nikunj · Description: The repository is currently **PUBLIC**, but ADR-0019 requires a private one. Either make it private, or approve an exception.
- Status: DONE (2026-12-16: the user made the repository private)

### H-15: Re-check the licences for GLEIF, Wikidata and CLDR before import
- Owner: Nikunj
- Status: TODO
