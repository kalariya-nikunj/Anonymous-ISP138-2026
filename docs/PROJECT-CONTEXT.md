# GFAC project context

This is the background a fresh developer or Claude session needs. It summarises decisions recorded elsewhere. Where they differ, the sources win: `.scratch/gnda/grilling-notes.md` (Q1–Q21) and `docs/adr/0001–0022`.

Last updated: 2026-12-16.

## 1. Vision and problem

**Global Finance Agent Coach (GFAC)** is a project for the ISP138 course at Ahmedabad University.

**Problem.** Indian retail investors (students, employees, business owners) can't watch global markets, news, geopolitics, corporate announcements and economic developments around the clock. Important global events often happen **while the Indian market is closed**, and investors struggle to understand what they mean for Indian markets, companies and their own portfolios.

**Full vision** (kept in view, mostly out of scope today):
- 20 logical AI Agents and 10 backend engines.
- Global and Indian news and market data.
- Read-only Demat/CAS portfolio import.
- Virtual paper trading with human-approved BUY/SELL/HOLD decisions.
- AI research and portfolio-specific notifications.
- IPO intelligence and GMP monitoring.
- Tax and P&L calculations.
- Stop-loss and circuit-limit monitoring.
- Technical analysis.

## 2. Current scope: Agent 01, the Global News Data Agent (GNDA)

The original 15 requirements:
1. Collect relevant financial news 24/7, subject to infrastructure and source availability.
2. A registry of **60 Source Groups**: 35 international media, 5 Indian financial media and 20 official institutions.
3. Official sources first: Fed, RBI, SEBI, NSE, BSE, SEC, OPEC, EIA and government announcements.
4. Permitted media sources where free access exists (Reuters, Bloomberg, CNBC, Moneycontrol, ET and others).
5. Official RSS, permitted free APIs and GDELT.
6. Deduplicate and group reports about the same event.
7. Filter out irrelevant news.
8. Categorise events.
9. Extract companies, countries, sectors and commodities.
10. Concise, evidence-based summaries.
11. Keep original links and timestamps.
12. Track credibility and verification.
13. Validated structured JSON for downstream Agents.
14. A working dashboard.
15. Handle source failures, rate limits and AI quota exhaustion gracefully.

**Boundaries with future Agents.**
- GNDA reports *what happened*, with evidence, plus factual market-session timing.
- It never predicts impact, never infers causation (an Attributed Claim records a source's own causal statement), never recommends and never touches portfolio data.
- These belong elsewhere:
  - market prices → the Global Market Data Agent;
  - GMP → the IPO Intelligence Agent;
  - impact → the Cross-Market Impact Analysis Agent;
  - portfolio matching → the Portfolio Sync Engine;
  - BUY/SELL/HOLD → future human-approved paper-trading Agents.

## 3. Mandatory constraints

- ₹0 a month: no mandatory paid service.
- Open source and permitted free tiers.
- Python backend and Next.js frontend on Vercel.
- Gemini free tier used selectively.
- Never fabricate news or present simulated data as real.
- Never bypass paywalls or access restrictions.
- No real-money trading or automated execution.
- No GNDA investment recommendations.
- The UI must reproduce `references/tradesphere_liquid_glass_ui.html` (ADR-0016).

## 4. Approved architecture (one line per decision)

| # | Decision | ADR |
|---|---|---|
| Q1 | An Article is stored separately from a Financial Event (one real-world occurrence). Duplicates are grouped before any AI call | 0001 |
| Q2 | Article identity is the normalised canonical URL. Changes create immutable Article Revisions. Corrections are captured passively | 0002 |
| Q3/Q9 | Verification Status is deterministic: OFFICIALLY_CONFIRMED, CORROBORATED (at least two independent Tier 1/2 origins), SINGLE_SOURCE or DISPUTED. Credibility Tiers 1–4 are assigned by humans. Issuer Disclosures count | 0003, 0009 |
| Q4 | Strict occurrence grouping. Supporting Evidence is kept apart from Related Coverage. No causation. When unsure, don't merge | 0004 |
| Q5 | Market-level India relevance through Relevance Channels. Filter Reasons. Pending Classification | 0005 |
| Q6 | Access Levels: OPEN, HEADLINE_AND_LINK, DISCOVERY_ONLY or UNAVAILABLE. A human Terms Review comes before activation. Private authenticated dashboard. Honest coverage counts | 0006 |
| Q7 | A portable run-once Collection Cycle every 15 minutes under a database lease. Oracle Always Free is preferred, with a Windows Task Scheduler fallback. Vercel only for the UI and light APIs. GitHub Actions only for CI | 0007 |
| Q8 | Supabase Free Postgres (psycopg, SQL migrations). Three or more least-privilege database roles. Retention tiers. An encrypted Evidence Archive. Storage guardrails at 70/85/95%. Nightly encrypted backups | 0008 |
| Q10 | Gemini is optional, budgeted, untrusted and validated. Summary Pending is used when it can't run. Headline-and-Link sources have AI off by default | 0010 |
| Q11 | A versioned taxonomy: 18 Categories, with Event Types under them. Deterministic Priority (HIGH/NORMAL/LOW) that never means impact | 0011 |
| Q12 | An Entity Master Registry with 8 kinds. A Company is kept apart from its Securities. Entity roles. Unresolved Mentions. No Person entities | 0012 |
| Q13 | Explainable grouping: syndication detection, then candidate narrowing, then TF-IDF and rule scoring, giving AUTO_ATTACH, BORDERLINE or NEW_EVENT. Conflicting facts block merges. Target merge precision is at least 95% | 0013 |
| Q14 | Immutable, JSON-Schema-validated Event Documents plus a transactional Postgres Notification Outbox. Consumer cursors. A Permission Envelope. Semantic versioning | 0014 |
| Q15 | Free reference data: GLEIF, Wikidata, SEC, CLDR and RBI. ISIN as the bridge. A curated alias registry. A GFAC Sector Taxonomy. Key Entities | 0015 |
| Q16 | The Liquid Glass reference UI. GNDA in Market News with an Event Detail modal. Data States. A `/control` Agent Control Centre. Roles VIEWER, REVIEWER and ADMIN. Review Decisions applied by the collector as the single writer | 0016, 0017 |
| Q17 | Connector Health States. Expected Cadence. Silent Feed detection. Circuit breakers. Retry-After respected. No evasion. Collection Gaps recorded | 0018 |
| Q18 | Private repo. Synthetic Fixtures. SSRF, XML and XSS defences. MFA for REVIEWER and ADMIN. Public-key-encrypted backups. Threat model | 0019 |
| Q19 | Ten test layers. Seven merge gates. Real-data evaluation kept private. NOT_YET_MEASURED where unmeasured. A server-side Screenshot-Safe Mode | 0020 |
| Q20 | English only in v1. Shared Financial Figure Normalisation. Fiscal Calendars. Market Session Context against a curated Indian Trading Calendar | 0021 |
| Q21 | Milestones M0–M5 approved. The final target is all of M0–M5 developed, tested and deployed by 20 Dec 2026 23:59 IST. M0 + M1 is intermediate | `grilling-notes.md` Q21 |
| Collab | The web app reads through Next.js route handlers backed by permission-filtering `api_*` views. Permission rules are implemented once, in the database and the collector (**proposed**) | 0022 |

## 5. Infrastructure (all free tier, limits to verify before deployment)

| Component | Choice | Notes |
|---|---|---|
| Collector | Python 3.12+, run-once CLI | Oracle Always Free if sign-up succeeds; otherwise Windows Task Scheduler on a team PC (honestly reported as not 24/7) |
| Database | Supabase Free: separate dev and prod projects | 500 MB; pauses after 7 idle days, which the 15-minute cycle prevents while collection runs |
| Auth | Supabase Auth, invite-only | MFA (TOTP) for REVIEWER and ADMIN |
| Frontend | Next.js on Vercel Hobby | Non-commercial academic use. No collection on Vercel |
| CI | GitHub Actions, private repo | About 2,000 minutes a month of free credit. Heavy suites run locally when needed |
| AI | Gemini free tier: LIGHT_MODEL and SUMMARY_MODEL from config | The key holder must be 18 or older. Free-tier prompts may be used by Google |

## 6. Data model (summary)

- **Source Group → Publication.** A Publication has a Media Owner, Access Level, Credibility Tier, Terms Review and Connector.
- **Article** (identified by canonical URL) **→ Article Revision** (immutable) **→** cited by a **Financial Event**.
- A Financial Event is versioned, with Event Links, Attributed Claims, Financial Figures, Entities with roles, Unresolved Mentions, Verification Status, Priority and Market Session Context.
- Each Event version produces an **Event Document**, published with **Notification Outbox** rows in the same transaction. Downstream consumers read these with Consumer Cursors.
- Supporting tables: Grouping Decisions, Cycle Records, Connector health, Review Decisions (append-only), Emergency Restrictions, audit, Entity Master Registry with Fiscal Calendars, Indian Trading Calendar.

## 7. AI, security and licensing (summary)

- **AI.** Deterministic logic first. One structured Gemini request per new or materially changed Event, sent only if every piece of evidence permits third-party AI processing.
- **AI validation.** Output must pass six checks: schema, citations, figures, grounding, entities and advice. Prompt injection is isolated, and AI never changes permissions or status.
- **Security.** Private repo. Secrets server-side only. Least-privilege database roles with deny-by-default and RLS. Only registered endpoints, behind an SSRF guard. defusedxml. CSP. Gitleaks, pip-audit and npm audit. Encrypted backups whose private key is kept offline.
- **Licensing.** Most media restrict automated or commercial reuse. Reuters and AP have no free feed. NSE terms ban automated collection, and BSE announcements are paid. GDELT is metadata only. Only reviewed, permitted Publications get activated. Restricted content never enters Git, CI, logs or screenshots.

## 8. Testing (summary)

The ten test layers and seven merge gates are in ADR-0020 and `.scratch/gnda/testing-strategy.draft.md`. Key points:
- CI never touches production databases, publishers or Gemini.
- Domain modules need at least 90% coverage.
- Visual regression runs against the reference at 1440, 1024 and 390 px.
- The 95% merge-precision target stays NOT_YET_MEASURED until real labelled data exists.

## 9. Known limitations and external blockers

- **Terms Reviews (human)** gate every real Connector. None has been completed yet.
- The NSE permission request has not been sent, and a reply is unlikely before 20 Dec.
- Oracle sign-up has not been attempted. Without it, collection runs only while a team PC is on.
- No real-data evaluation exists yet. Correction detection is passive only, and coverage of most international media will be headline-and-link or unavailable.
- The 60 Source Groups are defined only by count (35/5/20). Their members are named only where research covered them (`.scratch/gnda/source-research-2026-12-15.md`). Naming the rest is ticket H-03.
- Dashboard-only alerting: overnight failures can go unnoticed.

## 10. Current implementation state (2026-12-16)

- **No code exists.** The grilling (Q1–Q21) is complete. `docs/FINAL-SPECIFICATION.md` is written. Its confirmed (C) items are approved through grilling; its proposed (P) items await the user's approval. Tickets are in `.scratch/gnda/IMPLEMENTATION-TRACKER.md`.
- Git: see `handoff/INTEGRATION-STATUS.md` for the actual repository and branch state.
- An emergency MVP from 2026-12-15 was rolled back. Its backup is outside the repo at `D:\ISP138-mvp-backup-2026-12-15\`. **Don't reuse it** without the user's approval: its decisions (SQLite, skipping Gemini and EDGAR) were discarded.

## 11. Team and deadline

- **Repository:** `https://github.com/kalariya-nikunj/Anonymous-ISP138-2026` (private). Permanent branches: `main`, `Nikunj-Kalariya` and `Aaryan-Parmar`.
- **Developer 1:** Nikunj Kalariya (`Nikunj-Kalariya`). Backend, database, AI, financial intelligence, and integration owner. Uses the original Claude account.
- **Developer 2:** Aaryan Parmar (`Aaryan-Parmar`). Frontend, Liquid Glass UI and frontend integration. Uses a separate Claude account with no prior context, so this document set is their context.
- **Final target (Q21, approved):** complete GNDA development, testing and deployment (M0–M5) by **20 December 2026, 23:59 IST**. M0 + M1 is an intermediate milestone only. The critical path and risks are in `docs/IMPLEMENTATION-ROADMAP.md`.
- **Course deliverables after the build:**
  - Roast Room business analysis.
  - Real screenshots, using Open or Synthetic content only.
  - A **self-written** 500-word reflection. The team writes it, not Claude.
