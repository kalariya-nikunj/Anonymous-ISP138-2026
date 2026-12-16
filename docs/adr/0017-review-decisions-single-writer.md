# Human reviews are append-only Review Decisions applied by the collector under its writer lease

The dashboard and Agent Control Centre never modify GNDA domain tables. An authorised person's action is stored as an append-only Review Decision through a narrow authenticated Review API, whose database role can only insert review records. The collector applies approved decisions during a Collection Cycle under its writer lease. Before applying one, it re-checks the expected target version, the reviewer's permissions and the supporting evidence. It then creates new Event versions and transactional outbox notifications where needed, and keeps the full audit history. Roles are VIEWER, REVIEWER and ADMIN, enforced at the server and database boundaries. High-risk actions need a written justification. Publication activation and permission-expanding changes need two-person approval where applicable, and stay disabled if that approval is unavailable.

We chose this so that domain data has a single ordered writer. That keeps the deterministic rules, Event versioning and outbox commit ordering (ADR-0014) intact, and gives every human change an audit trail. The cost is latency: a decision takes effect at the next successful cycle, and no time is guaranteed when the collector is down.

## Consequences

- Restrictions are the exception to waiting. An authorised emergency restriction blocks prohibited content from being accessed or processed immediately, through a restriction record checked at the read and processing boundaries. The matching domain changes are still reconciled through the normal writer pipeline.
- A Review Decision whose target version has changed since it was made is not applied blindly. It is re-checked or returned for review.
- This partly settles the outbox commit-ordering question: reviews take the writer lease. The spec must still confirm the mechanism for every remaining writer.

## Amendment (2026-12-16, approved proposals P1, P5, P6)

- The writer lease is enforced in the database. A single lease row carries a fencing token. Every domain write transaction locks the row and checks that its token is current, so a stale collector can't commit. Outbox sequence values are assigned inside that check (spec R-OUT-03).
- Role changes and MFA recovery for privileged accounts are Review Decisions that need a different ADMIN to approve them. The proposer, approver and affected user must all differ.
- Both initial ADMINs come from a single one-time, audited `gnda bootstrap-admins` transaction that requires exactly two distinct users, so the second ADMIN never depends on a two-person approval that can't yet happen. The command refuses to run once any ADMIN exists. The break-glass procedure for losing both ADMINs is in `docs/security/privileged-account-recovery.md` (spec R-AUTH-03 and R-AUTH-04).
- Nikunj Kalariya and Aaryan Parmar are the two ADMINs, both with mandatory TOTP MFA.
