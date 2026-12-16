**CURRENT resume point (updated 2026-12-16, collaboration setup): Grilling Q1–Q21 COMPLETE (Q21 explicitly approved by the user: M0–M5 roadmap; final target = complete GNDA dev+test+deploy by 20 Dec 2026 23:59 IST; M0+M1 is only an intermediate milestone). Now executing the TWO-DEVELOPER COLLABORATION SETUP. See the progress table below; resume from the first item not DONE.**

## Collaboration setup progress (update after every major document)
Repo: https://github.com/kalariya-nikunj/Anonymous-ISP138-2026 . Permanent branches ONLY: main, Nikunj-Kalariya (Dev 1, backend/DB/AI/financial intelligence), Aaryan-Parmar (Dev 2, frontend/Liquid Glass/frontend integration). No per-ticket branches. Leave local checkout on Nikunj-Kalariya.

**GIT FINDINGS (verified 2026-12-16 via anonymous GitHub API + read-only clone):**
- Repo WAS public; the user made it **PRIVATE** on 2026-12-16 (verified `isPrivate: true`). Baseline pushed: remote main/Nikunj-Kalariya/Aaryan-Parmar = 573f2e8 (verified). NEXT: the user's decisions on proposals P1–P7 (spec items marked P), then implementation starts (Nikunj: GNDA-001 hook, 003, 004, 005).
- Remote branches: main=a944b14 (tag session-01), Nikunj-Kalariya=Aaryan-Parmar=**Aarin-Doshí**=840a7db. A 4th branch belongs to a third course teammate @aarind-hub (Aarin Doshi). Never delete it; ask the user.
- Existing main files: README.md, LOG.md, ideas.md (Session 1 course material). They must be preserved; the new README extends the existing one.
- gh CLI is not logged in. git ls-remote works anonymously.

| Item | Status |
|---|---|
| CLAUDE.md rewrite | DONE (3-branch + names corrected) |
| docs/agents/issue-tracker.md (single tracker) | DONE |
| docs/PROJECT-CONTEXT.md | DONE (corrected) |
| docs/FINAL-SPECIFICATION.md | DONE v1.0.0 (Q21 target corrected) |
| docs/SYSTEM-ARCHITECTURE.md | DONE |
| docs/API-CONTRACTS.md + contracts/fixtures (12 synthetic JSON) | DONE |
| docs/IMPLEMENTATION-ROADMAP.md | DONE |
| docs/TEAM-RESPONSIBILITIES.md | DONE |
| docs/IMPLEMENTATION-ROADMAP.md | DONE |
| docs/FRIEND-ONBOARDING.md (incl. bootstrap prompt) | DONE |
| README.md (extends existing Session 1 README) | DONE |
| .scratch/gnda/IMPLEMENTATION-TRACKER.md | DONE (53 code tickets: Nikunj 34, Aaryan 19; + 15 human tasks) |
| handoff/BACKEND-STATUS.md, FRONTEND-STATUS.md, INTEGRATION-STATUS.md | DONE (initial) |
| ADR-0022 (web reads via route handlers + api_* views) | DONE (proposed) |
| docs/security/ (threat-model.md, incident-response-runbook.md moved; licensing-and-content-policy.md new) | DONE |
| grilling-notes Q21 entry + stale Q16 placeholder fix + Q2r10 note | DONE |
| .gitignore / .gitattributes / PR template / CODEOWNERS / .env.example | DONE |
| Git local: repo initialised on top of origin history; Gitleaks 8.30.1 clean (history + tree); baseline commit d1a253a on local main; local Nikunj-Kalariya and Aaryan-Parmar fast-forwarded to d1a253a; checkout = Nikunj-Kalariya | DONE |
| Git PUSH (main, Nikunj-Kalariya, Aaryan-Parmar; fast-forward only, no force) | DONE 2026-12-16 after the user made the repo PRIVATE and logged in gh (kalariya-nikunj) |
| Memory update | DONE |


# GNDA session checkpoint: saved 2026-12-16

**[Superseded] Resume point: Q16 is still unanswered. On 2026-12-16 the user added a mandatory UI constraint (ADR-0016, CLAUDE.md), and Q16 was re-asked in a REVISED form that fits it (section 9). If that revised Q16 is unanswered, ask it again. Section 8 holds the superseded original for reference only.**
No implementation has started. The specification has not been written or approved.

## 1. Project overview and objectives

- **Project:** Global Finance Agent Coach (GFAC), ISP138 course, Ahmedabad University. A multi-agent financial intelligence platform for Indian retail investors who can't follow global markets around the clock.
- **Full vision (kept in view, not in scope today):** 20 logical Agents + 10 backend engines; global/Indian news and market data; read-only Demat/CAS portfolio import; virtual paper trading with human-approved BUY/SELL/HOLD; AI research; portfolio-specific notifications; IPO intelligence/GMP; tax and P&L; stop-loss/circuit monitoring; technical analysis.
- **Current scope:** Agent 01, the **Global News Data Agent (GNDA)**: collect financial news 24/7 (subject to infrastructure), a 60-Source-Group registry (35 international media, 5 Indian media, 20 official), official sources first, RSS/permitted APIs/GDELT, dedupe and group into Financial Events, filter, categorise, extract entities, evidence-based summaries, keep links and timestamps, credibility and verification, validated JSON for downstream Agents, a working dashboard, graceful failure handling.
- **Hard constraints:** ₹0/month; no mandatory paid services; open source and free tiers; Python backend, Next.js frontend on Vercel; Gemini free tier used selectively; never fabricate news or present simulated data as real; never bypass paywalls or access restrictions; no real-money trading; GNDA never gives investment recommendations.
- **Course assignment steps:**
  1. Matt Pocock Spec-Driven Development: grilling → spec → tickets. **We are here: grilling, at Q16.**
  2. Develop and test a working first version.
  3. Roast Room business analysis.
  4. Real screenshots.
  5. A self-written 500-word reflection.

## 2. Completed grilling questions (Q1–Q15, all confirmed by the user)

| Q | Topic | Decision record |
|---|---|---|
| Q1 | Output unit: Articles + Financial Events, linked | ADR-0001 |
| Q2 | Article identity = canonical URL; immutable Article Revisions; passive correction capture | ADR-0002 |
| Q3 | Independence rules; statuses OFFICIALLY_CONFIRMED / CORROBORATED / SINGLE_SOURCE / DISPUTED by deterministic rules | ADR-0003 (amended by 0009) |
| Q4 | Strict occurrence grouping; Supporting Evidence vs Related Coverage; no causation; when unsure, don't merge | ADR-0004 |
| Q5 | Market-level India relevance via Relevance Channels; exclusions; Filter Reasons; Pending Classification | ADR-0005 |
| Q6 | Access Levels (OPEN / HEADLINE_AND_LINK / DISCOVERY_ONLY / UNAVAILABLE); human Terms Review; explicit automation bans honoured; seek NSE permission; private authenticated dashboard; honest coverage | ADR-0006 |
| Q7 | Portable run-once Collection Cycle; Oracle Always Free preferred, Windows Task Scheduler fallback; no GitHub Actions or Vercel cron for collection; Cycle Records | ADR-0007 |
| Q8 | Supabase Free Postgres; three DB roles; tiered retention; encrypted offline Evidence Archive; storage guardrails; backups | ADR-0008 |
| Q9 | Credibility Tiers 1–4 (human-assigned); Corroborated needs Tier 1/2; Issuer Disclosures; SEC EDGAR priority Connector | ADR-0009 |
| Q10 | Gemini optional, budgeted, untrusted; validation checks; Summary Pending; HEADLINE_AND_LINK defaults to no AI; LIGHT_MODEL / SUMMARY_MODEL config | ADR-0010 |
| Q11 | Versioned two-level taxonomy (18 Categories); deterministic Priority (HIGH/NORMAL/LOW), never Impact; GMP excluded from facts | ADR-0011 + `taxonomy-v1.draft.yaml` |
| Q12 | Entity model: 8 kinds; issuer vs Security; validity periods; roles; Unresolved Mentions; no Person entities | ADR-0012 |
| Q13 | Grouping: syndication detection → candidate narrowing → explainable TF-IDF scoring → AUTO_ATTACH / BORDERLINE / NEW_EVENT; conflicting facts block merges; Grouping Decisions; gold set ≥95% merge-precision target | ADR-0013 |
| Q14 | Immutable Event Documents + transactional Postgres Notification Outbox; Consumer Cursors; Permission Envelope; tombstones; semver | ADR-0014 + `event-document-contract.draft.md` |
| Q15 | Reference data: GLEIF, Wikidata, SEC, CLDR, RBI; ISIN bridge; curated alias registry; own GFAC Sector Taxonomy; KEY_ENTITY flag; human-approved weekly snapshots | ADR-0015 |

**Every confirmed rule, field list and acceptance criterion is in `.scratch/gnda/grilling-notes.md`.** That file is the authoritative detail; this checkpoint only summarises it.

## 3. Confirmed architectural decisions (summary)

- **Data model:** Article (canonical URL) → immutable Article Revisions → Financial Events (versioned, cite Revisions), with Event Links, Attributed Claims, Entities with roles, and Unresolved Mentions.
- **Verification and trust:** deterministic Verification Status; human Credibility Tiers; Issuer Disclosures; conservative independence; Disputed overrides everything.
- **Sources and licensing:** a Source Registry of 60 Source Groups → Publications, each with an Access Level and Terms Review; disabled by default; Connectors; honest coverage counts calculated from health records.
- **Processing:** deterministic relevance filter → syndication detection → grouping → deterministic verification and Priority → selective, validated Gemini calls.
- **Runtime:** stateless run-once Python Collection Cycle every 15 min (configurable) under a database lease; idempotent; Cycle Records; Stale marking.
- **Storage:** Supabase Free Postgres (psycopg + SQL migrations); collector / dashboard / migration roles; retention tiers; Evidence Archive + manifest on the collector host; nightly encrypted backups.
- **Hosting:** Oracle Always Free (if obtainable) or a local Windows fallback for the collector; Vercel Hobby for the Next.js dashboard; GitHub Actions for CI only.
- **AI:** Gemini free tier, deterministic-first, an AI Budget with a priority order, schema/citation/figure/grounding/entity/advice checks, prompt-injection isolation, a cache keyed on Event version + evidence hash + model + prompt.
- **Output:** Event Documents (JSON Schema, semver) + transactional Notification Outbox, consumed at-least-once with cursors; Permission Envelope enforced at the boundaries.
- **Entities:** shared Entity Master Registry built from clearly licensed free sources, with human-approved refreshes.

## 4. Pending decisions and unresolved questions

**Grilling questions still to ask (Q16 is mandatory next):**
- **Q16 (asked, unanswered):** dashboard pages, roles, and how human reviews change data. Full text in section 8.
- **Likely later topics.** This is a planning aid only: none of these are decided, and the order and wording may change as answers reshape the design tree.
  - Connector health and failure handling (e.g. feeds that return HTTP 200 but are frozen, as found for Moneycontrol and old WSJ feeds; circuit breaking; dead-feed detection).
  - Security threat model (secrets, auth, malicious feed content such as XML/HTML/URLs, XSS in the dashboard).
  - Testing strategy (unit, contract, fixtures, gold-set evaluation, CI).
  - Language and time-zone scope.
  - v1 scope slice and milestones for the course deliverables.
  - Any branches that answers open up.
  - After grilling: write the spec (`.scratch/gnda/spec.md`), get approval, then create tickets.

**Open items the spec must settle (recorded during Q1–Q15):**
1. **Outbox commit ordering:** single writer under the Collection Cycle lease (human corrections take the same lease) vs a commit-safe watermark (ADR-0014).
2. **Figure "meaning and context" check:** a concrete deterministic design, or label it best-effort (Q10 note).
3. **Market-move thresholds** other than major equity indices (2%) are unset (`taxonomy-v1.draft.yaml`).
4. **Downstream notification details** for Event revisions (Q2 rule 10), now covered by the Q14 notification types; confirm the mapping in the spec.

**Human/organisational actions (become tickets; not started):**
- Terms Review for every Publication before activation.
- Academic permission request to NSE (corporate announcements + EQUITY_L.csv), optionally Bloomberg and other restricted sources.
- Oracle Cloud Always Free sign-up (card verification, 18+, Mumbai/Hyderabad capacity uncertain).
- The Gemini API key holder must be 18+ and accept Google's terms personally.
- Verify the Supabase 500 MB limit and the other free-tier limits before deployment.

## 5. Current project state (verified 2026-12-16)

```
D:\ISP138
├── CLAUDE.md                     (Agent skills config: local-markdown tracker, default triage labels, single-context domain docs)
├── GLOSSARY.md                   (73 terms, Q1–Q15)
├── docs/agents/                  (issue-tracker.md, triage-labels.md, domain.md)
├── docs/adr/                     (0001–0016; 0016 = mandatory Liquid Glass UI reference)
├── references/tradesphere_liquid_glass_ui.html (mandatory UI reference; never edit; SHA-256 86f4cbb1…540b)
└── .scratch/gnda/
    ├── SESSION-CHECKPOINT.md     (this file)
    ├── grilling-notes.md         (authoritative decision log, Q1–Q15 complete, Q16 pending)
    ├── source-research-2026-12-15.md
    ├── reference-data-research-2026-12-16.md
    ├── taxonomy-v1.draft.yaml    (design draft, not code)
    └── event-document-contract.draft.md (design draft, not code)
```

- **No code, dependencies, database or tickets exist in the project.** Not a git repository.
- **The emergency MVP was rolled back** on 2026-12-15. Its files (27,655 items) are backed up outside the project at `D:\ISP138-mvp-backup-2026-12-15\` with `MANIFEST.csv`. **All temporary MVP decisions are discarded** (SQLite, skipping Gemini, skipping SEC EDGAR, early tickets). Don't restore or reuse that code without the user's explicit approval.

## 6. Research completed

- `source-research-2026-12-15.md`: live feed tests and terms for 23 sources; GDELT (DOC API unreliable, raw 15-min files reliable, no article text); Gemini free tier (unpublished quotas, training use, 18+); Vercel, GitHub Actions, Supabase, Neon, Turso, Atlas and Oracle limits.
- `reference-data-research-2026-12-16.md`: NSE/BSE lists (blocked, no reuse licence), Wikidata (CC0, ~200 NSE companies), GLEIF (CC0, ~419k Indian entities), OpenFIGI (unclear field terms), SEC tickers, GICS (proprietary), CLDR, RBI/SEBI lists.
- GitHub Additional Product Terms (effective 27 Aug 2026), quoted in ADR-0007: Actions shouldn't be used "as part of a serverless application", nor, on GitHub-hosted runners, for activity unrelated to the software project.

## 7. How to resume the Matt Pocock grilling procedure

1. Load the skills: `/mattpocock-skills:grill-with-docs` (it loads `grilling` + `domain-modeling`).
2. Read, in order: `CLAUDE.md`, `GLOSSARY.md`, `docs/adr/*`, `.scratch/gnda/grilling-notes.md`, then this checkpoint.
3. **The user's working rules (from their grilling instructions):**
   - Ask **one question at a time**. For each: explain the options, the recommended option, the reasoning and the technical trade-offs. Word it so "yes" accepts the recommendation.
   - Challenge assumptions on scalability, data quality, licensing, zero cost, security, reliability, testing and deployment. Never assume a source is freely accessible.
   - Look up facts yourself (sub-agents for research); put only decisions to the user.
   - After each answer: update `GLOSSARY.md` (domain terms only, no implementation detail), add an ADR only when the decision is hard to reverse, surprising and a real trade-off, and append the decision to `grilling-notes.md` with STATUS: COMPLETE.
   - Don't skip unresolved questions. **Don't implement anything until grilling is complete and the spec is approved.** Don't apply any emergency-MVP restrictions.
4. **Re-ask Q16 exactly as in section 8**, then continue with the next frontier question.

## 8. Q16: ORIGINAL text (superseded by the revised Q16 in section 9; kept for reference)

> ❓ **Q16** - **What does the dashboard contain, who can do what, and how do human reviews change data?**
>
> Requirement 14 asks for "a working news dashboard". The earlier questions have also piled up a lot of **human work**: Terms Reviews, tier assignments, Unresolved Mentions, merge and split corrections, contradiction reviews, Pending Classification, entity refresh diffs and Key Entity designations. All of that needs a place to happen.
>
> **Hidden conflict:** Q8 made the dashboard's database role **read-only**, and Q14 relies on commit-ordered writes. But review actions *write*. If the dashboard edits domain tables directly, it bypasses the collector's lease, the outbox's ordering and the deterministic rules.
>
> **Recommended answer to the conflict: Review Decisions.** The dashboard never edits domain data. A reviewer's action is stored as an append-only **Review Decision** (who, what, reason, evidence, timestamp) through a narrow Review API, whose database role can insert *only* into the review-decision table. The **next Collection Cycle applies** approved decisions under its lease, re-runs the deterministic rules, creates new Event versions and writes outbox notifications in the same transaction. One writer, ordered commits, a full audit trail. The cost is that a review takes effect within about 15 minutes, not instantly.
>
> **Roles** (Supabase Auth, invite-only, checked on the server for every request):
>
> | Role | Who | Can do |
> |---|---|---|
> | **VIEWER** | Professors, TAs, evaluators | Read the Event feed, Event details, coverage and operations |
> | **REVIEWER** | Team members | VIEWER + Unresolved Mentions, merge/split, contradictions, Pending Classification, entity diffs |
> | **ADMIN** | 1–2 named team members | REVIEWER + Terms Review and Publication activation, Credibility Tiers, Key Entities, AI Budget, taxonomy and policy versions |
>
> High-risk actions (activating a Publication, changing an Access Level or tier) need a written justification. **Two-person approval** (one proposes, another approves) is optional but recommended for Publication activation.
>
> **Pages:**
> 1. **Event Feed:** Events sorted by Priority then freshness, filtered by Category, Event Type, Priority, Verification Status, Entity, Publication and date. Each card shows its Verification Status, Priority with reasons, Credibility Tiers, and a Validated Summary or Summary Pending. Times in IST.
> 2. **Event Detail:** version history, evidence by role (Supporting vs Related Coverage, syndicated copies marked), facts vs Attributed Claims, entities with roles, Event Links, and (for reviewers) Grouping Decisions. Every element obeys its Permission Envelope.
> 3. **Source Coverage:** the Q6 counts (planned → operational) and per-Publication health.
> 4. **Operations:** Cycle Records, freshness, gaps, success rate, AI Budget, storage use and Evidence Archive status.
> 5. **Review Queues:** one queue per review type, with counts and ages.
> 6. **Entity Registry:** browse Entities, identifiers, provenance and the coverage figures from Q15.
> 7. **Public demo view (optional):** no login, content allowed for public display only. Effectively Open Publications.
>
> **Always shown:**
> - A "Not investment advice" notice.
> - Plain-language explanations of Verification Status, Credibility Tier and Priority (which are three different things).
> - A **Stale** banner when collection is behind.
> - A coverage disclaimer ("x of 60 planned Source Groups operational").
>
> **Kept out of v1:**
> - Push or email alerts to users (portfolio notifications are a downstream Agent's job).
> - Real-time websockets (the page refreshes by polling every minute or so).
> - User-facing search across the archive.
>
> ➡️ Recommended: **yes.**
> - The dashboard never writes domain data. Reviews are append-only Review Decisions through a narrow Review API, applied by the next Collection Cycle under its lease, with new Event versions and outbox notifications.
> - Three roles (VIEWER, REVIEWER, ADMIN), checked on the server. Written justification for high-risk actions, and two-person approval recommended for activating Publications.
> - The seven pages above, with the always-shown notices.
> - No push alerts, websockets or archive search in v1.

## 9. Q16 (REVISED 2026-12-16 for the UI constraint): the version to ask

The revised question is the last assistant message of the 2026-12-16 session. In summary, it asks the user to confirm:
- the **Review Decision** mechanism (unchanged from the original);
- **VIEWER / REVIEWER / ADMIN** roles (unchanged);
- **how GNDA maps onto the reference UI**: Market News tab = Event feed, Event detail in a Liquid Glass modal, footer strip = top Events, badge slot = Category + Verification Status + Priority (no Bullish/Bearish cues);
- **data-state labels** LIVE / DEMO / UNAVAILABLE / STALE replacing the prototype's "Live" wording;
- **GFAC branding and the signed-in user** in place of "TradeSphere" and "Nikunj";
- **a Liquid Glass login screen**, with the whole app behind auth (Q6) and an optional public demo shell;
- **the Agent Control Centre** as a separate route with the user's 10 sections;
- **IPO GMP shown only as demo** until the IPO Intelligence Agent exists;
- the same **v1 exclusions** (no push alerts, websockets or archive search).
The conflicts it resolves are listed under "UI constraint" in grilling-notes.md.
