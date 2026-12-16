# Integration status (owner: Nikunj Kalariya, integration owner)

| Field | Value |
|---|---|
| Last update | 2026-12-16 (IST) |
| Repository | https://github.com/kalariya-nikunj/Anonymous-ISP138-2026 |
| Visibility | **PRIVATE** (verified 2026-12-16 via `gh repo view`: `isPrivate: true`, after the user changed it from public). Complies with ADR-0019 |
| Collaborators (verified) | kalariya-nikunj (admin), aaryankumarp-hash, aarind-hub |
| Remote branches (verified after push, 2026-12-16 via `git ls-remote`) | `main`, `Nikunj-Kalariya`, `Aaryan-Parmar` = `573f2e8` (shared context baseline); `Aarin-Doshí` = `840a7db` (untouched); tag `session-01` = `a944b14` |
| Shared context baseline on main | Pushed 2026-12-16 as the commit after `a944b14` (fast-forward; history preserved). `Nikunj-Kalariya` and `Aaryan-Parmar` fast-forwarded to the same commit. `Aarin-Doshí` untouched |
| Contract version live | 1.1.0 (doc + fixtures; JSON Schemas pending GNDA-003) |
| Endpoints real vs mock | All mock |
| Deployments | None. Production deploy needs approval from both developers recorded here |
| Production collector host | None |
| Cross-team blockers | H-02, H-01, H-05 |

## Git log of integration events
- 2026-12-16: remote inspected read-only; existing history preserved (Session 1 README/LOG/ideas on main).
- 2026-12-16: Gitleaks 8.30.1 clean (history + working tree). User made the repository private. Baseline pushed to main; personal branches fast-forwarded. No force-push.
- 2026-12-16: push by Nikunj (fast-forward: main a944b14..573f2e8, Nikunj-Kalariya and Aaryan-Parmar 840a7db..573f2e8). Remote hashes verified. Aaryan can now clone and start GNDA-010.
