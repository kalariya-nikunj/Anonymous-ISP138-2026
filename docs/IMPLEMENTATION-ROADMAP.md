# GNDA implementation roadmap: M0–M5 by 20 Dec 2026, 23:59 IST

The user approved Q21 on 2026-12-16. **Final target: complete GNDA development, testing and deployment, M0–M5.** M0 + M1 is an intermediate milestone. Tickets are in `.scratch/gnda/IMPLEMENTATION-TRACKER.md`.

## 1. Schedule

| Day | Nikunj Kalariya (`Nikunj-Kalariya`) | Aaryan Parmar (`Aaryan-Parmar`) | Human tasks | Exit check |
|---|---|---|---|---|
| **D0** 16 Dec, evening | GNDA-001 baseline (pushed) | Onboarding. Read the docs. Local GNDA-010 scaffold | H-01 starts, H-02, H-09, H-10, H-14 | Both clones build. Contracts read |
| **D1** 17 Dec | 003 contracts (09:00–12:00), 004, 005, 007, 008, 020, 002 | 010, 011, 013, then start 012 | H-01 official reviews, H-03, H-05 | **M0 DONE.** Schemas frozen, migrations from empty in CI, reference baselines captured |
| **D2** 18 Dec | 021, 022, 023, 024, 025, 026, 028 | 012 finished, 031, 032, 033, 034, 035 | H-01 approvals, H-06 | Pipeline end to end on fixtures. UI complete on mocks |
| **D3** 19 Dec | 029, 030 (**real collection starts**), 027, 040, 042, 043, 044, 041, start 048 | 036 integration, 037 Vercel deploy, 050, 045, 051 | H-04, H-07, H-11 (only if data allows), H-13 | **M1 DONE** (intermediate): deployed, authenticated, real official Events. M2 on main |
| **D4** 20 Dec | 046, 047, 048, 054, 060, 061, 062, 063, 067 | 049, 052, 053, 064, 065 | H-12 | M3, M4 and M5 merged by **18:00 code freeze** |
| **D4** 18:00–23:59 | GNDA-066 report, final deploy, verification | Visual and E2E final run, screenshots in screenshot-safe mode | Both approve the release | Release recorded in INTEGRATION-STATUS by 23:59 |

## 2. Critical path

```
H-14 visibility -> GNDA-001 push -> 003 contracts -> 004 -> 005 schema -> 020 -> 021 -> 022 -> 023 -> 024 -> 025 -> 026 -> 028 api views
     -> 036 PostgresAdapter -> 037 Vercel -> 054 review application -> 066 release
H-01 Terms Reviews -> 029 real Connectors -> 030 collection running -> (data accumulates) -> H-11 gold set -> 062 measured precision
```
- The **backend chain is the critical path**: about 12 sequential tickets before integration. Aaryan is never blocked by it, because all UI work runs on `contracts/fixtures` through the MockAdapter until GNDA-036.
- **The shared dependencies** are the contracts (003), the `api_*` views (028) and the auth role model (005, 031). Each needs both developers to approve.

## 3. Rules for safe parallelism

1. The contracts are frozen after GNDA-003. A change needs a PR approved by both developers, and the contract version is bumped.
2. Each developer works only in their own directory (CLAUDE.md ownership table). The tracker's ticket lines are edited only by their owner.
3. Both developers merge `origin/main` into their own branch at least twice a day (start of session, after lunch) and before every PR.
4. Integration points have dedicated tickets (028 → 036 → 037) and are recorded in `handoff/INTEGRATION-STATUS.md`.

## 4. Risks and honest assessment

| Risk | Likelihood | Effect | Response (quality is never weakened) |
|---|---|---|---|
| The backend chain is very large for 4 days | High | M3–M5 partly unfinished | Order by the critical path. Aaryan may take a clean, isolated Python ticket (048 session engine, 041 figures) **only by explicit agreement** recorded in the tracker |
| H-01: a source's terms forbid use | Medium | Fewer real sources | Keep it disabled and report the coverage honestly. Synthetic fixtures for tests |
| Repository visibility (H-14) | Resolved 2026-12-16 | — | The repository is now private |
| No Gemini key (H-04) | Medium | No validated summaries | Events stay SUMMARY_PENDING, which is a supported state |
| No Oracle (H-07) | High | No 24/7 operation | Local scheduler, honestly reported (ADR-0007) |
| Gold set needs at least 200 real pairs; data only starts on D3 | **Very high** | 95% precision not measurable by 20 Dec | Reported as **NOT_YET_MEASURED** (ADR-0020). This acceptance criterion is expected to remain unachieved |
| NSE permission (H-08) | Certain | No NSE data | Stays disabled. Documented |
| Supabase pauses after 7 idle days | Low during the build | DB paused | The 15-minute collection keeps it active |

## 5. Expected state at the deadline (forecast, not a claim)

- **Likely achievable:**
  - M0, M1 and M2.
  - Most of M3 (normalisation, session context, a basic entity seed).
  - M4.
  - M5: backups, GDELT, security suites and Screenshot-Safe Mode.
- **Likely unachieved or unmeasured:**
  - Measured merge precision (NOT_YET_MEASURED).
  - Continuous 24/7 operation without Oracle.
  - Full naming of the 60 Source Groups if H-03 slips.
  - NSE coverage.
  - Live summaries if H-04 isn't done.
- Everything is reported in the GNDA-066 quality report.
