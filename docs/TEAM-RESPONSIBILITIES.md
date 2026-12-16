# Team responsibilities and collaboration protocol

## 1. People, branches, Claude accounts

| | Nikunj Kalariya (Developer 1) | Aaryan Parmar (Developer 2) |
|---|---|---|
| GitHub | `kalariya-nikunj` (repository owner) | `aaryankumarp-hash` |
| Permanent branch | `Nikunj-Kalariya` | `Aaryan-Parmar` |
| Claude account | The original account, which holds the full grilling history | A separate account. Its context comes from these docs only |
| Role | Backend, database, AI, financial intelligence, **integration owner** | Frontend, Liquid Glass UI, frontend integration |
| Handoff file | `handoff/BACKEND-STATUS.md`, `handoff/INTEGRATION-STATUS.md` | `handoff/FRONTEND-STATUS.md` |
| ADMIN in GFAC | Yes | Yes (two ADMINs are needed for two-person approval) |

The remote also has a branch `Aarin-Doshí` belonging to course teammate `@aarind-hub`. It isn't part of this two-developer plan, and **nobody deletes or writes to it** without that teammate's and the user's agreement.

## 2. Workstreams

**Nikunj (backend, DB, AI, financial intelligence):**
- Python collector.
- Source and Connector Registry.
- Schema, migrations and `api_*` views.
- Article processing and revisions.
- Event engine.
- Relevance.
- Verification and Priority.
- Grouping and syndication.
- Gemini.
- Entity Master Registry.
- Financial normalisation.
- Market Session Context.
- Notification Outbox.
- Review Decision application.
- Scheduling and collector deployment.
- Backup and recovery.
- GDELT.
- Evaluation harness.
- Release report.

**Aaryan (frontend, UX):**
- Next.js app.
- Liquid Glass port of all 5 tabs and the responsive layout.
- Auth UI and MFA.
- Market News, the Event Detail modal, the footer and the bell.
- `/control` with all 10 sections: Source Coverage, Operations, AI Budget, Human Review, Entity Registry, Outbox, Admin Configuration, Audit History.
- `/api/v1` route handlers.
- MockAdapter and PostgresAdapter.
- Frontend, E2E and visual tests.
- Screenshot-Safe UI.
- Vercel deployment.
- Indian Trading Calendar data entry (H-06).

**Shared (approval from both needed):**
- `contracts/` and `docs/API-CONTRACTS.md`.
- The `api_*` view definitions.
- The auth role model.
- Production deployments.
- Decisions that change the spec or an ADR, which also need the user.

## 3. Git protocol (three permanent branches only)

```
main                 integrated, verified; changes only by PR; never force-pushed
Nikunj-Kalariya      Nikunj's working branch -> PR into main
Aaryan-Parmar        Aaryan's working branch -> PR into main
```
**Daily loop (each developer, on their own branch):**
```bash
git switch <your-branch>
git fetch origin
git merge origin/main            # never rebase a pushed branch; never force-push
# ... work, commit with ticket IDs:  git commit -m "GNDA-033: Market News filter chips"
gitleaks detect --source . --no-banner
git push origin <your-branch>
# ticket done -> open PR <your-branch> -> main, fill the checklist, request review
```
**Rules:**
- Never commit to the other developer's branch.
- Never push directly to `main`.
- Never use `git push --force` or `--force-with-lease`.
- Never rewrite history.
- If a merge from `main` conflicts in a file you don't own, stop. Coordinate with its owner instead of resolving their side.
- Migrations: only Nikunj creates files in `db/migrations/`. They are numbered and never edited after merging.
- PR merge method: **merge commit**, which preserves history. Delete nothing.

**Merge checklist.** It's in the PR template. Free-plan private repositories can't enforce branch protection, so the reviewer ticks it by hand:
- G1 lint, format and types.
- G2 tests, with the actual output pasted.
- G3 gitleaks clean, no high or critical vulnerabilities, no restricted content or secrets.
- G4 at least 90% coverage on touched domain modules.
- G5 visual regression within tolerance, or an approved baseline.
- G6 contract compatibility.
- G7 docs and handoff updated.
- A shared-file change has the other developer's approval.

## 4. Handoff protocol

- Update your own handoff file after each completed ticket and **before ending every session**, then commit and push it on your branch.
- Each entry records:
  - last update time (IST);
  - branch and HEAD commit;
  - active ticket;
  - completed work;
  - changed files;
  - available APIs and views;
  - pending dependencies;
  - known issues;
  - tests run, with their **actual** results;
  - next action.
- Nikunj keeps `INTEGRATION-STATUS.md` current with: what's merged on `main`, which contract version is live, which endpoints are real or still mock, deployment state, and the cross-team blockers.
- A fresh Claude session starts by reading CLAUDE.md, then its own handoff file, then INTEGRATION-STATUS, then the tracker.

## 5. Environment and secrets

- Each developer keeps their own `.env` (never committed). `.env.example` and `web/.env.example` hold placeholders only.
- Local development uses local Postgres or the Supabase **dev** project, with each developer's own credentials. Production credentials go only on the collector host and in Vercel env vars, and are shared only through a private channel (never Git, chat logs or screenshots).
- Only one production collector may run. The lease enforces this, and the host is recorded in INTEGRATION-STATUS.
- Never share Claude account credentials or session tokens.

## 6. GitHub setup state

The actual state, verified each time, is recorded in `handoff/INTEGRATION-STATUS.md`. The clone and checkout steps for Aaryan are in `docs/FRIEND-ONBOARDING.md`.
