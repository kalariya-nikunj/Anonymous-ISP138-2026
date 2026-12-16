# GNDA final specification (Agent 01)

**Status: v1.1.0. Fully approved.** Confirmed (C) items come from grilling Q1–Q21. The former proposals P1–P7 were **approved by the user on 2026-12-16**, with the security refinements noted on each row (marked **C\***). No proposed items remain.
- Version 1.0.0-draft, 2026-12-16.
- Sources: grilling Q1–Q21 (`.scratch/gnda/grilling-notes.md`, which is normative for detail), ADRs 0001–0022, and the policy drafts in `.scratch/gnda/`.

## 0. How to read this

- Each requirement has an ID (`R-AREA-NN`), a status and its ADR.
- **Status legend:**
  - **C**: confirmed by the user in grilling.
  - **P**: proposed in this spec to close a gap; it needs approval.
  - **X**: external blocker (a human or third party).
- **Implementation state:** as of 2026-12-16, **every requirement is UNIMPLEMENTED**. Live implementation and test status is tracked per ticket in `.scratch/gnda/IMPLEMENTATION-TRACKER.md`, which maps tickets to requirement IDs. This file is updated when a milestone is accepted.
- Detailed field lists live in these normative appendices (C):
  - A1 `event-document-contract.draft.md`
  - A2 `connector-policy.draft.md`
  - A3 `taxonomy-v1.draft.yaml`
  - A4 `financial-figure-normalisation-policy.draft.md`
  - A5 `indian-trading-calendar.draft.md`
  - A6 `docs/security/threat-model.md`
  - A7 `docs/security/incident-response-runbook.md`
  - A8 `testing-strategy.draft.md`
  - A9 `docs/API-CONTRACTS.md`

## 1. Scope

**In scope:**
- The GNDA collector (Python).
- Postgres schema.
- Event Documents and outbox.
- The GFAC web app (Next.js). This covers the full Liquid Glass shell with future-Agent areas labelled with Data States, GNDA in Market News, and `/control`.
- Auth and roles.
- CI quality gates.
- Deployment: Vercel, Supabase, and a collector host.

**Out of scope (C):**
- Future Agents' logic (prices, IPO/GMP, mutual funds, portfolios, trading, impact analysis, recommendations).
- Push, email or WebSocket alerts.
- Full archive search.
- Non-English processing.
- Person entities.
- Any real trade execution.

## 2. Sources, licensing and registry (ADR-0006, 0009, 0018)

| ID | Requirement | St |
|---|---|---|
| R-SRC-01 | The registry holds 60 Source Groups (35 international media, 5 Indian media, 20 official). Each group contains Publications with the fields listed in Q6 rule 2 plus the Q3 fields (Media Owner, source type, country, wire affiliations) and the Q20 fields (date convention, default IANA time zone, timestamp precision) | C |
| R-SRC-02 | The members of each group are named by the team (H-03). Unnamed members are recorded as visible PLANNED placeholders and count as planned, never as registered or operational. Members are never invented or silently dropped (P7) | C* |
| R-SRC-03 | Access Level is one of OPEN, HEADLINE_AND_LINK, DISCOVERY_ONLY or UNAVAILABLE. Every Publication is provisional and disabled until a human Terms Review approves it. Activating a Publication, or expanding its permissions, needs two-person approval | C |
| R-SRC-04 | Explicit automation bans are honoured even when RSS exists. Never bypass paywalls, CAPTCHAs, auth, rate limits or robots rules, and never rotate identities. NSE and Bloomberg stay disabled pending written permission | C/X |
| R-SRC-05 | Credibility Tiers 1–4 are assigned by humans with a justification. Unknown GDELT domains default to Tier 4. A tier grants no collection rights | C |
| R-SRC-06 | Issuer Disclosures (regulated filing channels, SEC EDGAR, approved company sites) can officially confirm the issuer's own action. EDGAR requests carry an identifiable User-Agent and stay within fair-access limits | C |
| R-SRC-07 | Coverage counts (planned, registered, reviewed, enabled, operational, discovery-only, restricted, failing) are computed from records and never hardcoded | C |
| R-SRC-08 | Connector Health States: HEALTHY, DEGRADED, SILENT_FEED, FAILING, BLOCKED or DISABLED. Expected Cadence with silent-feed detection at about 3× the maximum gap. Circuit breaker persisted across restarts. Retry-After honoured. 401, 403 and challenges mark the Connector BLOCKED and open a Terms Review. Redirect and SSRF rules apply. Defensive parsing. Flood limits. Gap tracking (A2) | C |
| R-SRC-09 | Polite collection: conditional requests, one concurrent request per host, a truthful bot User-Agent with contact details, robots.txt cached | C |
| R-SRC-10 | GDELT raw 15-minute files are used for discovery only: metadata and links, with backfill from checkpoints | C |

## 3. Collection Cycle and runtime (ADR-0007, 0008)

| ID | Requirement | St |
|---|---|---|
| R-RUN-01 | One command runs one Collection Cycle, then exits. It runs on both Windows and Linux. The default interval is 15 minutes, every day of the year | C |
| R-RUN-02 | A database lease prevents overlapping cycles. Collection is idempotent. Each Connector fails on its own without stopping the others. Each cycle ends with status SUCCESS, PARTIAL, FAILED or SKIPPED | C |
| R-RUN-03 | Each cycle writes a Cycle Record (fields in Q7 rule 7, plus the Q10 AI metrics) and a heartbeat. Missed schedules are detected. Data is marked STALE after its freshness threshold | C |
| R-RUN-04 | Host: Oracle Always Free (X: sign-up), with a Windows Task Scheduler fallback that is honestly reported as not 24/7 | C/X |
| R-RUN-05 | **Single writer:** the collector is the only process that writes domain tables. Review Decisions and Emergency Restrictions are the only rows the web app inserts | C |

## 4. Articles and revisions (ADR-0001, 0002)

| ID | Requirement | St |
|---|---|---|
| R-ART-01 | Article identity is the normalised canonical URL. Tracking parameters and fragments are stripped. AMP and mobile URLs are merged only when they are proven equivalent. Feed GUIDs are scoped to their own feed. One Article exists however many routes find it (Q2 rules 1–6) | C |
| R-ART-02 | A change to the headline, summary or permitted content creates a new immutable Article Revision. Only permitted fields are stored | C |
| R-ART-03 | Corrections are captured passively, only when an Article reappears. Comprehensive correction detection is documented as not guaranteed | C |
| R-ART-04 | Language is detected. Non-English Articles get Filter Reason UNSUPPORTED_LANGUAGE, and their share is measured | C |

## 5. Relevance (ADR-0005)

| ID | Requirement | St |
|---|---|---|
| R-REL-01 | Market-level India relevance via the Relevance Channels and exclusions in Q5 | C |
| R-REL-02 | Deterministic filtering first. Gemini is used only for batched ambiguous cases. When there's no AI budget, the Article becomes PENDING_CLASSIFICATION; it is never discarded | C |
| R-REL-03 | Filter Reason codes are the eight from Q5 plus UNSUPPORTED_LANGUAGE. Filtered Articles are kept for 7 days and are never grouped or summarised. Official Sources are never auto-discarded | C |

## 6. Events, grouping and verification (ADR-0003, 0004, 0009, 0013)

| ID | Requirement | St |
|---|---|---|
| R-EVT-01 | A Financial Event is one occurrence. Supporting Evidence is kept apart from Related Coverage. Rumour, scheduled and confirmed are separate linked Events. No causation; an Attributed Claim records a source's own statement. Occurrence-date provenance is one of explicit, inferred, publication_fallback or unknown | C |
| R-EVT-02 | Syndication and near-duplicate detection (MinHash/SimHash, wire credits, Media Owner) runs before grouping. Syndicated copies never count as independent | C |
| R-EVT-03 | Candidates are narrowed by Entities, Event Type, date and Open Event Window. Scoring uses TF-IDF plus rules. Bands are AUTO_ATTACH, BORDERLINE or NEW_EVENT. BORDERLINE goes to AI only if every piece of evidence permits AI and budget remains. Conflicting material facts block a merge and create a contradiction record | C |
| R-EVT-04 | A Grouping Decision record is kept for every decision. Ordering is stable. Merges and splits keep historical IDs, and Tombstones are created | C |
| R-EVT-05 | Verification Status is computed deterministically by the Q3 and Q9 rules. CORROBORATED needs at least two independent Tier 1 or 2 origins. Tier 4 alone is capped at SINGLE_SOURCE. DISPUTED overrides the other statuses. Status is recalculated whenever evidence changes | C |
| R-EVT-06 | Material Corrections trigger re-evaluation and a new Event version | C |
| R-EVT-07 | The merge-precision target is at least 95%, measured on a private labelled set. It is reported NOT_YET_MEASURED until then | C |

## 7. Classification and Priority (ADR-0011)

| ID | Requirement | St |
|---|---|---|
| R-CLS-01 | Taxonomy v1 (A3) has 18 Categories. Each Event has exactly one primary Event Type, and the Category is derived from it. Unknown types go to OTHER_FINANCIAL | C |
| R-CLS-02 | Priority (HIGH, NORMAL or LOW) comes from the versioned Priority Policy, with stored factors and reasons. Gemini never sets Priority. Priority is never shown as impact | C |
| R-CLS-03 | Market-move thresholds: an initial 2% for **designated** major equity indices (a configurable list in the Priority Policy, subject to historical testing). **For other instruments the threshold stays unset in v1.** A move the source reports is recorded only as a fact or Attributed Claim, with no threshold-driven Event Type (P3) | C* |
| R-CLS-04 | No GMP in verified facts. No target prices | C |

## 8. Entities, figures, time (ADR-0012, 0015, 0021)

| ID | Requirement | St |
|---|---|---|
| R-ENT-01 | The Entity Master Registry has 8 kinds. Companies and Securities are separate. Identifiers have validity periods. Every field has provenance. Entity roles are PRIMARY_SUBJECT, PARTICIPANT or MENTIONED. There are no Person entities | C |
| R-ENT-02 | Resolution follows the order in Q12 rule 7. Unresolved Mentions never trigger portfolio matching | C |
| R-ENT-03 | Seed data comes from GLEIF, Wikidata, SEC EDGAR, CLDR and RBI (with acknowledgement), with weekly reviewable snapshots and diffs. The target is about 200–300 Companies plus institutions, commodities, currencies and indices. OpenFIGI and NSE/BSE lists stay disabled | C/X |
| R-FIG-01 | The shared Financial Figure Normalisation Engine (A4) uses Decimal arithmetic. Comparison outcomes are EQUIVALENT, COMPATIBLE, CONFLICTING, NOT_COMPARABLE or INSUFFICIENT_CONTEXT. There is no cross-currency comparison. This defines the Q10 "meaning and context" figure check | C |
| R-FIG-02 | Fiscal periods are resolved only from verified issuer Fiscal Calendars. Otherwise they stay UNRESOLVED | C |
| R-TIM-01 | Timestamps are stored in UTC and displayed in IST. The five timestamp kinds are kept distinct. Per-Publication date conventions and time zones apply. Nothing is invented | C |
| R-TIM-02 | Market Session Context (8 states) is computed against the curated Indian Trading Calendar (A5), together with the next regular opening. The calendar data is entered by a human (H-06) | C |

## 9. AI (ADR-0010)

| ID | Requirement | St |
|---|---|---|
| R-AI-01 | One structured request goes to SUMMARY_MODEL per new or materially changed Event. LIGHT_MODEL handles batched classification and BORDERLINE cases. Results are cached by Event version, evidence hash, model and prompt | C |
| R-AI-02 | Content goes to Gemini only if every piece of evidence permits third-party AI processing. Headline-and-Link sources default to AI off | C |
| R-AI-03 | The AI Budget sets daily requests, tokens and RPM, with the priority order from Q10. A rate limit is distinguished from an exhausted quota. No paid fallback | C |
| R-AI-04 | Six validators (schema, citations, figures per R-FIG-01, grounding, entities, advice detection). One retry is allowed, after which the Event becomes SUMMARY_PENDING. Prompt injection is isolated. AI never changes status, permissions or budgets | C |
| R-AI-05 | The Gemini key holder is 18 or older and has accepted Google's terms personally (H-04) | X |

## 10. Downstream contract (ADR-0014)

| ID | Requirement | St |
|---|---|---|
| R-OUT-01 | Event Documents follow A1: JSON Schema 2020-12, semantic versioning starting at 1.0.0, validated before exposure, immutable | C |
| R-OUT-02 | The Event Document and its outbox rows are written in one transaction. Notification types are as in A1 | C |
| R-OUT-03 | **Commit ordering (P1):**<br>• Every domain write comes from the single collector holding the writer lease, and it commits sequentially.<br>• The lease is **enforced in the database**: a single `writer_lease` row holds holder, expiry and a monotonically increasing **fencing token**.<br>• Every domain write transaction locks the lease row (`SELECT … FOR UPDATE`) and checks that its token is current and unexpired. A stale or expired holder's writes are rejected.<br>• Outbox `delivery_sequence` values are assigned inside that check, so they follow commit order.<br>• Adding a second writer requires a commit-safe watermark and a major review | C* |
| R-OUT-04 | **Correction mapping (Q2 rule 10, P2):** a Material Correction emits EVENT_CORRECTED, plus VERIFICATION_CHANGED or PRIORITY_CHANGED if either changed. A retraction that invalidates claims emits EVENT_DISPUTED. Spelling-only and formatting-only changes emit nothing | C* |
| R-OUT-05 | Consumers use durable cursors, process each notification at least once and are idempotent per (event_id, version). Tombstones are kept. Snapshots allow resync. Outbox retention is bounded | C |
| R-OUT-06 | The Permission Envelope is set per restricted field. Derived content inherits the most restrictive permissions of its sources. It is enforced at the service and database boundary | C |

## 11. Storage, retention, backup (ADR-0008)

| ID | Requirement | St |
|---|---|---|
| R-DB-01 | Supabase Free Postgres with separate dev and prod projects (or local Postgres for dev). Versioned SQL migrations | C |
| R-DB-02 | Least-privilege database roles (P4): `gnda_collector` (domain read/write), `gnda_dashboard` (SELECT on `api_*` views only), `gnda_review_api` (EXECUTE on the validating submission functions only, with no direct table privileges), `gnda_migrator` (DDL). Deny by default, RLS where exposed, no grants to anonymous users | C* |
| R-DB-03 | Retention tiers (Q8 rule 3). The Evidence Archive is encrypted and carries a manifest. Storage guardrails trigger at 70, 85 and 95% | C |
| R-DB-04 | Nightly pg_dump is encrypted with the public key, keeping 7 daily and 4 weekly copies. The private key is held offline (H-12). Restores are tested | C |

## 12. Web app (ADR-0016, 0017, 0022)

| ID | Requirement | St |
|---|---|---|
| R-UI-01 | A faithful port of the reference: all five tabs and the top navigation, the Liquid Glass CSS, and the 1080 and 680 px breakpoints. Prototype defects are fixed without changing the visual design. GFAC brand. The authenticated user's name | C |
| R-UI-02 | Every future-Agent component shows a Data State badge. Nothing synthetic is labelled "Live". Paper trading is clearly simulated. No real execution | C |
| R-UI-03 | Market News is the Event feed, with the cards, filters (including session filters) and pagination from ADR-0016 | C |
| R-UI-04 | The Event Detail modal shows the full field set from ADR-0016 and Q20 rule 9, within the Permission Envelope | C |
| R-UI-05 | The footer shows the top three Events by Priority, then freshness. The bell panel lists HIGH-priority, corrected, disputed and verification-changed Events, plus newly BLOCKED or SILENT_FEED Connectors | C |
| R-UI-06 | Mandatory notices: not investment advice, actual coverage, freshness, stale warnings, and what Verification Status, Credibility Tier and Priority each mean | C |
| R-UI-07 | `/control` has 10 sections, with access set per role | C |
| R-UI-08 | Every data request goes through Next.js route handlers (`/api/v1`, A9). The browser never queries Postgres or Supabase tables directly. The handlers read only the permission-aware `api_*` views (ADR-0022, P4) | C* |
| R-UI-09 | A mock adapter returns synthetic data labelled DEMO. It is used only for development or when explicitly configured, and the UI shows the DEMO state (P4) | C* |
| R-UI-10 | Screenshot-Safe Mode filters content on the server (in the `api_*` views and route handlers) and is read-only | C |

## 13. Auth, roles, reviews (ADR-0017, 0019)

| ID | Requirement | St |
|---|---|---|
| R-AUTH-01 | Supabase Auth, invite-only. The whole app requires login. The public demo is disabled by default | C |
| R-AUTH-02 | Roles are VIEWER, REVIEWER and ADMIN, enforced on the server. MFA (TOTP, AAL2) is required for REVIEWER and ADMIN privileged operations. No one can change their own role | C |
| R-AUTH-03 | **Role changes (P5):**<br>• `user_roles` is changed only by a USER_ROLE_CHANGE Review Decision that one ADMIN proposes and a **different** ADMIN approves. The collector applies it, and self-approval is rejected in SQL and again in the collector.<br>• **Secure initial bootstrap of BOTH ADMINs:** a one-time `gnda bootstrap-admins --admin <user_id> --admin <user_id>` command, run by the migrator on a trusted machine, sets up **both** initial ADMINs (Nikunj Kalariya and Aaryan Parmar) in **one** transaction.<br>• It requires exactly two distinct, existing, invited Supabase users. It refuses to run if any ADMIN already exists, and it writes an audit entry naming both.<br>• Creating one ADMIN alone is impossible. That prevents the deadlock where a second ADMIN could only be approved by an ADMIN who doesn't exist yet.<br>• Neither ADMIN gets privileged access until they enrol TOTP MFA (AAL2). Every later ADMIN is added only through USER_ROLE_CHANGE | C* |
| R-AUTH-04 | **Audited account recovery (P5):**<br>• Password reset uses Supabase's invite-only email flow.<br>• An MFA reset or factor removal for a REVIEWER or ADMIN needs an ADMIN_ACCOUNT_RECOVERY Review Decision approved by a different ADMIN.<br>• The affected user's privileged sessions are revoked, and the user must re-enrol MFA before privileged access returns.<br>• Every step is audited. Recovery never changes roles.<br>• **No self-approval:** the proposer, the approver and the affected user must all be different people, which the SQL submission function and the collector both enforce.<br>• If **both** ADMINs lose access at once, a documented break-glass procedure applies (`docs/security/privileged-account-recovery.md`). The migrator role on a trusted machine performs it, it is audited, and it is reported in INTEGRATION-STATUS | C* |
| R-REV-01 | Review Decisions are append-only. The collector applies approved ones under the lease after re-checking them, creates new Event versions, writes outbox rows and adds an audit entry. Applying a decision within 15 minutes is never guaranteed | C |
| R-REV-02 | Two-person approval (no self-approval) for Publication activation, permission expansion and role changes | C |
| R-REV-03 | An Emergency Restriction takes effect immediately on the read path, because `api_*` views exclude restricted content. The collector checks restrictions before every fetch and AI call | C* |
| R-REV-04 | Nikunj Kalariya and Aaryan Parmar are both ADMIN, as two ADMINs are needed for two-person approval. **MFA (TOTP) is mandatory for both.** Professors and TAs are VIEWER (P6) | C* |

## 14. Security (ADR-0019; A6, A7)

R-SEC-01 to R-SEC-17 are the 17 rules of Q18, adopted as written (C). They include:
- SSRF guard and defusedxml;
- CSP and secure headers;
- secrets kept server-side, least privilege, Gitleaks in pre-commit and CI;
- MFA, CSRF protection and rate limits;
- host hardening;
- encrypted backups;
- Actions pinned to commit SHAs and dependency auditing;
- privacy notice;
- incident runbook.

**Residual-risk owners (P7, approved):**
- Nikunj: collector host, database, backups, AI and secrets.
- Aaryan: web app, auth UI, CSP and headers.
- Both: licensing and Terms Reviews.

## 15. Testing and quality (ADR-0020; A8)

R-QA-01 to R-QA-20 are the 20 rules of Q19 (C):
- Ten test layers and gates G1–G7.
- At least 90% coverage on these domain modules: url_identity, verification, priority, grouping decisions, permissions, normalisation, session context and review validation.
- Visual baselines at 1440, 1024 and 390 px.
- Private real-data evaluation, with NOT_YET_MEASURED where it can't be measured.
- Quality reports.

## 16. Milestones (Q21)

The order M0 → M5 is confirmed. The detailed tickets are in the tracker.

| M | Name | Contents |
|---|---|---|
| M0 | Foundations | Repo, CI gates, contracts, migrations, registry, policies, fixtures, web scaffold, visual baselines |
| M1 | Walking skeleton | Official Open sources end to end, then the Liquid Glass shell and Market News, modal, footer and auth, on the local collector and Supabase |
| M2 | Media and grouping depth | Headline-and-Link Connectors, syndication, full scoring, health states |
| M3 | Entities, figures, time | Registry seed, resolution, normalisation, fiscal calendars, session context |
| M4 | Control Centre and reviews | 10 sections, Review Decision application, MFA, two-person approval, restrictions, audit |
| M5 | Hardening | GDELT, retention and archive, backups, Oracle, full security and visual suites, evaluation, Screenshot-Safe Mode, resource tests |

**Delivery target (C, Q21 approved by the user on 2026-12-16):**
- The final target is **complete GNDA development, testing and deployment, M0–M5, by 20 Dec 2026 23:59 IST**.
- M0 + M1 is an intermediate milestone, not the final delivery.
- Anything an external blocker (§17) prevents, or that fails a gate, is reported honestly as unachieved. It is never faked, and its gate is never weakened.
- Screenshots use official Open-source Events or Synthetic Fixtures.

## 17. External blockers (X)

| ID | Blocker | Blocks | Owner |
|---|---|---|---|
| H-01 | Terms Reviews (official sources first) | Every real Connector, and real-data screenshots | Nikunj, with Aaryan as second approver |
| H-02 | Supabase dev and prod projects | Integration and deployment | Nikunj |
| H-03 | Naming the 60 Source Groups | Completing R-SRC-02 | Nikunj, with Aaryan reviewing |
| H-04 | Gemini key (holder aged 18 or older) | Live summaries. Without it, Events stay SUMMARY_PENDING | Nikunj |
| H-05 | Vercel account and project | Web deployment | Aaryan |
| H-06 | Indian Trading Calendar data entry | R-TIM-02 next-opening values | Aaryan |
| H-07 | Oracle sign-up | 24/7 collection | Nikunj |
| H-08 | NSE (and optionally Bloomberg) permission emails | NSE sources; not expected before the deadline | Nikunj |
| H-12 | Backup key pair, kept offline | R-DB-04 | Nikunj |

## 18. Acceptance

A milestone is accepted when:
- all of its tickets meet the per-ticket Definition of Done (A8);
- G1–G7 pass;
- the acceptance criteria of every requirement it touches are met (the Q1–Q20 "Acceptance" rules in `grilling-notes.md`);
- the release quality report lists every unmet or unmeasured item.
