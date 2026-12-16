# GFAC: Global Finance Agent Coach (ISP138, Ahmedabad University)

This is a multi-agent financial intelligence platform for Indian retail investors. The current build is **Agent 01, the Global News Data Agent (GNDA)**. GNDA collects permitted financial news, groups it into verified Financial Events and publishes validated Event Documents for future Agents.

**Final deadline: complete GNDA development, testing and deployment (M0–M5) by 20 December 2026, 23:59 IST.** Two developers, two Claude Code accounts, one private GitHub repo: `https://github.com/kalariya-nikunj/Anonymous-ISP138-2026`.

## Load this context before working

Read these in order, and only as far as your task needs:
1. `docs/PROJECT-CONTEXT.md`: background and current state.
2. `docs/FINAL-SPECIFICATION.md`: requirements, with each item's status.
3. `docs/API-CONTRACTS.md`: the frozen frontend/backend contract.
4. `docs/SYSTEM-ARCHITECTURE.md`
5. `GLOSSARY.md`: use its terms exactly.
6. The relevant `docs/adr/*`. Detailed policies live in `.scratch/gnda/*.draft.md`.
7. Your handoff file in `handoff/`, then `.scratch/gnda/IMPLEMENTATION-TRACKER.md`.

The decision log is `.scratch/gnda/grilling-notes.md` (Q1–Q21). It is authoritative where it conflicts with a summary.

## Hard constraints (never trade these for the deadline)

- **₹0 a month.** No paid APIs, subscriptions, auto-upgrades or paid fallbacks. Open source and verified free tiers only.
- Python collector, Next.js frontend on Vercel, Supabase Free Postgres. Gemini free tier is optional, budgeted and untrusted (ADR-0010).
- Never fabricate news, and never present synthetic or demo data as live. Never bypass paywalls, CAPTCHAs, auth, rate limits, robots rules or automation bans (ADR-0006, ADR-0018).
- Nothing executes real trades. GNDA never makes investment recommendations or impact predictions. Priority is not Impact (ADR-0011).
- Unreviewed Publications stay disabled. A human Terms Review comes before any activation.

## Mandatory UI reference

`references/tradesphere_liquid_glass_ui.html` is the visual and interaction baseline for the whole app (ADR-0016).
- **Never edit it.** SHA-256: `86f4cbb19644ce3e2f871efe2538e5af37897fd4407bbbe3bcf48f6b2b33540b`.
- Port its CSS and components. No generic admin template, sidebar or component library.
- Keep all five tabs. GNDA lives in Market News, the footer strip and the Event Detail modal.
- Every future-Agent component shows a Data State badge: DEMO, PLANNED, UNAVAILABLE, LIVE or STALE.
- Administration lives in `/control` (ten sections). Reviews follow ADR-0017.
- A substantial visual change needs the user's explicit approval.

## Security and licensing (ADR-0019)

- Never commit, log, screenshot or attach any of these:
  - secrets, keys or tokens, including Claude account or session data;
  - `.env` files;
  - real portfolio or Demat data;
  - production exports;
  - restricted publisher content, including recorded feed responses.
- Use labelled Synthetic Fixtures for restricted Publications. A private repo does not make content licensed.
- Collected content and Gemini output are untrusted. Fetch only from registered, approved endpoints, with SSRF guards. Parse XML with defusedxml.
- Secrets stay server-side only. `.env.example` holds placeholders. Never use the Supabase service-role key where a narrower role works.
- Run Gitleaks before every push.

## Ownership boundaries

| Area | Owner |
|---|---|
| `collector/`, `db/migrations/`, `fixtures/synthetic/`, `config/policies/`, `.github/workflows/ci-python.yml` | Developer 1, **Nikunj Kalariya**: backend, database, AI and financial intelligence (branch `Nikunj-Kalariya`) |
| `web/`, `.github/workflows/ci-web.yml` | Developer 2, **Aaryan Parmar**: frontend, Liquid Glass UI and frontend integration (branch `Aaryan-Parmar`) |
| `contracts/`, `docs/API-CONTRACTS.md`, DB views named `api_*`, auth role model | **Shared.** Changing them needs a PR approved by both developers |
| `docs/`, ADRs, `GLOSSARY.md`, the tracker | Either developer may propose changes. Changing a decision needs the user's approval |
| `handoff/BACKEND-STATUS.md` / `FRONTEND-STATUS.md` / `INTEGRATION-STATUS.md` | Nikunj / Aaryan / Nikunj, who is the integration owner |

- Only Developer 1 writes database migrations.
- Permission, verification and Event rules are implemented **once**: in Python and in the `api_*` SQL views. The web app never re-implements them.

## Workflow

There are exactly **three permanent branches**: `main` (integrated and verified), `Nikunj-Kalariya` and `Aaryan-Parmar`. No per-ticket branches.
1. Work only on **your own** branch. Start each session with `git switch <your-branch>`, `git fetch origin` and `git merge origin/main`. Never rebase a pushed branch.
2. Pick an unblocked ticket you own from `.scratch/gnda/IMPLEMENTATION-TRACKER.md` and set it to `IN_PROGRESS`. Put the ticket ID in commit messages, for example `GNDA-020: ...`.
3. Domain rules use the `tdd` skill: write a failing test first and confirm why it fails.
4. When a ticket is done, open a PR from your branch into `main` and work through the merge checklist in `.github/pull_request_template.md`. That covers gates G1–G7 (ADR-0020), and the other developer reviews any shared or contract change.
5. Update your handoff file. Record actual test output; never write "passing" without running the tests.
6. Rules:
   - Never push directly to `main`. Never force-push any branch. Never commit to the other developer's branch.
   - Never touch another developer's ticket or unmerged branch without explicit agreement.
   - Never silently change an architectural decision.
   - Never weaken or delete valid tests.
   - Never call live publishers or Gemini in CI.
   - Report an unmeasured quality target as NOT_YET_MEASURED.

## Commands

GNDA-001, -004 and -010 make these real. Until then they are the target commands.
- Python (repo root): `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy collector`, `uv run pytest`
- Web: `pnpm -C web lint`, `pnpm -C web typecheck`, `pnpm -C web test`, `pnpm -C web test:e2e`, `pnpm -C web test:visual`
- Security: `gitleaks detect --source . --no-banner`, `uv run pip-audit`, `pnpm -C web audit`

## Agent skills

### Issue tracker

Tickets live in one authoritative file, `.scratch/gnda/IMPLEMENTATION-TRACKER.md`. See `docs/agents/issue-tracker.md`.

### Triage labels

Uses the five default triage labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
