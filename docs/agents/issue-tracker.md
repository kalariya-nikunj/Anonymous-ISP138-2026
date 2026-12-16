# Issue tracker: one authoritative markdown tracker

The user decided on 2026-12-16, for two-developer collaboration, that implementation tickets live in **one file**: `.scratch/gnda/IMPLEMENTATION-TRACKER.md`. This replaces the earlier one-file-per-ticket convention.

## Conventions

- Feature directory: `.scratch/gnda/`. The approved spec is `docs/FINAL-SPECIFICATION.md`.
- Each ticket is a `### GNDA-NNN: title` section with these fields: Milestone, Owner, Depends on, Description, Acceptance criteria, Implementation status, Test status, Branch, Blockers.
- Human (non-code) tasks use `### H-NN: title` sections with the same fields.
- Implementation status values: `TODO`, `IN_PROGRESS`, `IN_REVIEW`, `DONE`, `BLOCKED`, `DEFERRED`.
- Test status values: `NOT_STARTED`, `WRITTEN`, `PASSING (date, command)`, `FAILING (date)`, `NOT_YET_MEASURED`.
- Triage role (see `triage-labels.md`) may be added as a `Triage:` field when a ticket needs it.
- Only a ticket's owner edits its status fields. Anyone may append under `Comments:` in that ticket.
- To avoid merge conflicts, change only your own tickets' lines, in your feature branch, and commit them with the work.

## When a skill says "publish to the issue tracker"

Append a new ticket section to the tracker, using the next free ID.

## When a skill says "fetch the relevant ticket"

Read the matching section of `.scratch/gnda/IMPLEMENTATION-TRACKER.md`.
