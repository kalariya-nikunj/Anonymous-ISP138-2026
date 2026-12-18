# Zavix AI — Implementation plan

Source of truth: `Zavix-AI-Blueprint.md` and `CLAUDE.md`. This file turns them into ordered, testable steps.
Each milestone ends with tests passing, a demo command, and a `PROGRESS.md` update. We stop for review at each gate.

## Ground rules (apply to every milestone)

- ₹0 extra spend. No paid APIs, no billing, no metered overage.
- No real trades, payments, Demat/broker links. Virtual money only, in separate paper books.
- Every piece of data carries a **mode**: LIVE, DELAYED, END OF DAY, REPLAY, MANUAL, SYNTHETIC, FIXTURE or STALE. Simulated data is never labelled live.
- Store times in UTC, display in IST (UTC+05:30).
- Money is stored as integer paise; calculations are plain deterministic code, never a language model.
- Every agent works without AI first. An AI model, if ever added, is optional and has a local fallback.
- Treat feed and document text as data, never as instructions.

## Milestone 0 — Foundations (this session)

| Step | Deliverable | Status |
|---|---|---|
| 0.1 | Folder structure, plan, coding standards, data-permission register | done |
| 0.2 | Project-local Python 3.13 virtual environment (`.venv`) and `pyproject.toml` | done |
| 0.3 | Shared core: UTC/IST time helpers, hashing, agent result contract (Pydantic) | done |
| 0.4 | Money in paise with Indian ₹ formatting; replay clock that cannot go backwards or past its end | done |
| 0.5 | Instruments (validated ISIN, dated NSE/BSE symbols), books (manual / paper / clone), purchase lots, watchlists; synthetic sample portfolio | done |

Still open in Milestone 0: corporate actions (splits, bonuses) and trading-session calendar - needed by Agents 03/06 and the simulator.

## Milestone 1 — Research agents, each standalone

| # | Agent | First acceptance test (from blueprint) | Status |
|---|---|---|---|
| 01 | Global Event Intelligence (event collector + digest) | Five reposts of one Fed statement → one event; a correction supersedes it | **built, awaiting review** |
| 02 | India impact analyst (rule map, no AI) | A crude surge separates producers, processors and consumers | **built, awaiting review** |
| 03 | Portfolio and risk analyst (computed, no AI) | A watched stock has no weight in P&L; unknown exposure stays unknown | **built, awaiting review** |
| 04 | Evidence reviewer (rule-based, no AI) | Rejects a fabricated citation, a future filing, an unsupported confidence % | **built, awaiting review** |

### Agent 01 scope (CLAUDE.md "first task")

1. Command-line collector with offline fixtures: Fed release, RBI release, duplicate, revision, malformed item. ✅
2. SQLite storage of links, publication time, first-observed time, versions and hashes; dedup without losing corrections; IST morning digest with links and visible coverage gaps; no predictions. ✅
3. Optional official feed retrieval with timeouts, safe XML parsing, offline fallback; disabled until URLs and terms are verified and the owner approves. ✅ (code present, switched off)
4. Tests: repeat imports, revisions, invalid timestamps, unavailable sources, no future information in historical reports. ✅

### Source expansion (from the owner's media lists — see `docs/MEDIA_SOURCES.md`)

Official sources first (free, primary): BoJ, ECB, PIB India, SEBI, NSE/BSE announcements, USFDA, OPEC, US EIA. Then media RSS feeds whose terms allow personal use, always labelled unconfirmed. Each one: terms check → owner approval → fixture tests → enable.

## Milestone 2 — Specialist agents, each standalone

05 Company & fund · 06 Technical (TA-Lib after licence check) · 07 IPO · 08 Multilingual assistant (English, Hindi, Hinglish, Gujarati; local templates as fallback).

| # | Agent | First acceptance test | Status |
|---|---|---|---|
| 05 | Company & fund analyst (computed, no AI) | A stale fund factsheet cannot establish current exposure | **built, awaiting review** |
| 06 | Technical analyst (pure Python, no AI) | Ignore incomplete bars; distinguish a split from a collapse | **built, awaiting review** |
| 07 | IPO analyst (rule-based, no AI) | A corrected offer document replaces old terms; grey-market quotes never drive an action | **built, awaiting review** |
| 08 | Multilingual assistant (templates, no AI) | All four languages preserve amounts, dates, caveats and citations | **built, awaiting review** |

## Milestone 3 — Integrated command-line morning report + forecast register

Scheduler (Windows Task Scheduler, only after approval) runs 01→02→03→04. Forecasts are frozen at first observation and scored later against buy-and-hold, an index and a simple trend rule.

| Part | Status |
|---|---|
| Integrated briefing `zavix-brief` (01→02→03→04, review gate, run record) | **built, awaiting review** |
| Agents 05-07 in the briefing, reviewed by Agent 04, fund look-through in 03, new assistant topics | **built, awaiting review** |
| One-step script `scripts/morning_briefing.ps1` | built, **not scheduled** (needs approval) |
| Forecast register and evaluation against baselines | not started (no forecasts are produced yet) |

## Milestone 4 — Ledger and paper trading simulator

Double-entry journal in paise, orders/reservations/fills, stops that can fail to fill, clone isolation, reset per paper book only, tax scenarios, CSV/XLSX/PDF export.

| Part | Status |
|---|---|
| Ledger, orders, reservations, modelled fills, splits, clone, reset, kill switch, limits, backup/restore, reconcile (`zavix-paper`) | **built, awaiting review** |
| Read-only practice-book view on the local website | **built** |
| Placing orders from the website (decision 0003: token + origin + JSON checks) | **built, awaiting review** |
| Automatic mode (tested rule, loss limits, explicit activation per book) | not started - deliberately refused for now |
| Practice IPO applications and allotment | not started |
| Tax scenarios and CSV/XLSX/PDF exports | not started (needs verified, versioned tax rules) |
| Encrypted backups | not started (no encryption in the standard library; Windows Home has no BitLocker) |

## Milestone 5 — Local website

FastAPI bound to localhost, then React + TypeScript + Vite reusing the prototype's CSS look (dark glass panels, Inter/SF font stack, green/red/amber accents). Every quote shows source, mode and age.

| Part | Status |
|---|---|
| Read-only local site `zavix-web` (standard-library server on 127.0.0.1, prototype CSS unchanged, plain JavaScript) | **built, awaiting review** |
| Decision: no FastAPI/React yet - nothing to install, low memory, and a read-only site needs neither. Revisit when the simulator needs write requests (Milestone 4) | recorded in docs/decisions/0002 |
| Write actions (paper orders, manual lots) | waits for Milestone 4 |

## Milestone 6 — Private shadow trial, then a legal review before any public use

See the SEBI notes in the blueprint. Public demos use fictional instruments.
