# Onboarding: Aaryan Parmar (Developer 2, frontend and Liquid Glass UI)

Everything you need is in this repository. You don't need Nikunj's Claude conversation.

**Deadline: complete GNDA development, testing and deployment by 20 Dec 2026, 23:59 IST.**

## 1. What we're building (60-second version)

**GFAC (Global Finance Agent Coach)** helps Indian retail investors keep up with global events, especially those that happen while the Indian market is closed.

**Agent 01 (GNDA)** collects *permitted* financial news, groups reports into verified **Financial Events**, and shows them in the **Market News** tab of our Liquid Glass dashboard. It also has an admin **Agent Control Centre** at `/control`.

GNDA never predicts prices, never recommends trades and never shows fake data as real.

## 2. Your role

You own `web/`: the Next.js app.
- Port the reference UI `references/tradesphere_liquid_glass_ui.html` faithfully. **Never edit that file.**
- Build Market News, the Event Detail modal, the footer and bell, auth and MFA, the 10 `/control` sections, the `/api/v1` route handlers, both data adapters, the frontend tests and visual regression, and the Vercel deployment.
- Nikunj owns the Python collector, the database, the `api_*` views and the AI.
- Contracts are shared: any change needs both of your approvals.

## 3. Setup (Windows, macOS or Linux)

**Prerequisites:**
- Git.
- Node.js 20 LTS or newer, then `npm i -g pnpm` (or `corepack enable`).
- Claude Code.
- Gitleaks:
  - Windows: `winget install Gitleaks.Gitleaks`
  - macOS: `brew install gitleaks`
- Optional: Python 3.12 and `uv`, to run the backend tests locally.

```bash
git clone https://github.com/kalariya-nikunj/Anonymous-ISP138-2026.git
cd Anonymous-ISP138-2026
git fetch origin
git switch Aaryan-Parmar          # your permanent branch (tracks origin/Aaryan-Parmar)
git merge origin/main             # bring in the shared context baseline
git log --oneline -5              # confirm you see the "shared context baseline" commit
```

**After GNDA-010 creates `web/`:**
```bash
cp web/.env.example web/.env.local   # fill ONLY your own dev values; never commit .env*
pnpm -C web install
pnpm -C web dev                      # GNDA_DATA_SOURCE=mock -> synthetic DEMO data
```

Install the Matt Pocock skills plugin in Claude Code: run `/plugin`, then install `mattpocock-skills` from the official marketplace. That's how you get the `tdd` skill.

## 4. Reading order

1. `CLAUDE.md`: the rules, ownership and workflow.
2. `docs/PROJECT-CONTEXT.md`
3. `docs/API-CONTRACTS.md` and `contracts/fixtures/*.json`: **your main contract**.
4. `docs/adr/0016-liquid-glass-reference-ui.md` (especially "Confirmed mapping"), `0017`, `0022`.
5. Open `references/tradesphere_liquid_glass_ui.html` in a browser and click through every tab.
6. `docs/FINAL-SPECIFICATION.md` §12 (UI) and §13 (auth).
7. `docs/SYSTEM-ARCHITECTURE.md` §7–9.
8. `GLOSSARY.md`: use these exact terms in UI copy.
9. `docs/TEAM-RESPONSIBILITIES.md`, `docs/IMPLEMENTATION-ROADMAP.md`.
10. `.scratch/gnda/IMPLEMENTATION-TRACKER.md` (your tickets), `handoff/FRONTEND-STATUS.md`, `handoff/INTEGRATION-STATUS.md`.
11. When you need them: `.scratch/gnda/testing-strategy.draft.md`, `docs/security/`.

## 5. Your tickets, in order

| Day | Tickets |
|---|---|
| D0–D1 | **GNDA-010** scaffold, CI and headers · **GNDA-011** reference baselines · **GNDA-013** Data and Mock adapters · start **GNDA-012** shell port |
| D2 | GNDA-012 finished · **031** auth and MFA · **032** `/api/v1` handlers · **033** Market News · **034** Event modal · **035** footer and bell |
| D3 | **036** PostgresAdapter, once Nikunj's 028 is merged · **037** Vercel · **050** `/control` shell · **045** Source Coverage · **051** Overview, Operations, Cycles and AI Budget |
| D4 | **049** Entity Registry and session display · **052** Human Review Centre · **053** Outbox, Admin Configuration and Audit · **064** Screenshot-Safe Mode · **065** full E2E, visual and accessibility suite |
| Human | **H-05** Vercel account · **H-06** Indian Trading Calendar data · second approver on **H-01** Terms Reviews |

## 6. Non-negotiables for the UI

- **Reproduce the reference exactly:** its CSS variables, glass blur, radii, tabs, ticker, KPI pills, sidebar cards, modal and toast, at the 1080 and 680 px breakpoints. No generic admin templates or component libraries.
- **Every future-Agent component shows a Data State badge** (DEMO, PLANNED, UNAVAILABLE, LIVE or STALE). Remove "Live" wording from demo values. Mock data always shows DEMO.
- **No impact wording.** Remove "Bullish Cue", replace it with neutral Verification Status and Priority badges, and never say "moving markets".
- Missing values display as "unavailable", never as `0`.
- Paper trading is labelled simulated. Buy and Sell never execute anything real.
- Security:
  - no `dangerouslySetInnerHTML` for content;
  - external links use `rel="noopener noreferrer"`;
  - strict CSP;
  - secrets server-side only;
  - the browser never talks to Supabase tables, only to `/api/v1`.
- Don't reimplement domain rules in TypeScript (permissions, verification, Priority). Display what the API returns (ADR-0022).
- A substantial visual change needs the user's (Nikunj's) explicit approval, through H-13.
- Never commit real publisher headlines, screenshots of restricted content or secrets.

## 7. Commands

```bash
pnpm -C web lint && pnpm -C web typecheck && pnpm -C web test
pnpm -C web test:e2e          # Playwright
pnpm -C web test:visual       # screenshot comparison vs reference baselines
gitleaks detect --source . --no-banner
```

## 8. Coordination and handoff

- Work only on `Aaryan-Parmar`. Merge `origin/main` into it at the start of every session.
- When a ticket is done, open a PR into `main` and fill in the checklist.
- Update `handoff/FRONTEND-STATUS.md` before ending every session, with actual test output, then push.
- Need a backend change or have a contract question? Write it under "Pending dependencies" in your handoff file and tell Nikunj. Don't edit `collector/`, `db/` or the contracts on your own.

## 9. Bootstrap prompt (paste into your fresh Claude Code session, run from the repository root)

```
You are working as Developer 2 (Aaryan Parmar) on the private GFAC repository, in this directory.
Context: GFAC is an ISP138 (Ahmedabad University) multi-agent financial platform. We are building Agent 01, the
Global News Data Agent (GNDA). Grilling (Q1–Q21) and the specification are complete; you have NO access to the
original design conversation, so the repository documents are your only source of truth. Do not invent decisions.

1. Read, in order: CLAUDE.md, docs/FRIEND-ONBOARDING.md, docs/PROJECT-CONTEXT.md, docs/API-CONTRACTS.md,
   contracts/fixtures/*.json, docs/adr/0016-*.md, docs/adr/0017-*.md, docs/adr/0022-*.md, GLOSSARY.md,
   docs/FINAL-SPECIFICATION.md (sections 12–13), docs/SYSTEM-ARCHITECTURE.md (sections 7–9),
   docs/TEAM-RESPONSIBILITIES.md, docs/IMPLEMENTATION-ROADMAP.md, handoff/FRONTEND-STATUS.md,
   handoff/INTEGRATION-STATUS.md, and my tickets (Owner: Aaryan) in .scratch/gnda/IMPLEMENTATION-TRACKER.md.
   Open references/tradesphere_liquid_glass_ui.html and study it. NEVER edit that file.
2. Verify: `git branch --show-current` must print Aaryan-Parmar. If not, run `git switch Aaryan-Parmar`.
   Then `git fetch origin && git merge origin/main`. Never force-push, never push to main, never touch
   Nikunj-Kalariya or any other branch, never edit collector/, db/ or contracts/ without Nikunj's approval.
3. Summarise back to me: my role, the non-negotiable UI and security rules, my first three tickets and
   their acceptance criteria, and any inconsistency you find in the docs. Then wait for my go-ahead.
4. When I approve, start with GNDA-010, then GNDA-011, GNDA-013, GNDA-012. Use the tdd skill for logic.
   Build only against docs/API-CONTRACTS.md and contracts/fixtures via a MockAdapter that always reports
   data_state "DEMO". Never present synthetic data as live. Never add secrets or real publisher content.
5. Before every commit run lint, typecheck, tests and `gitleaks detect`. Report actual command output,
   never assumed results. Update handoff/FRONTEND-STATUS.md and the status lines of my own tickets in the
   tracker at the end of each ticket and before ending the session. Commit messages start with the ticket
   ID (e.g. "GNDA-010: ..."). Open a PR from Aaryan-Parmar into main when a ticket is done.
Deadline: 20 December 2026, 23:59 IST.
```
