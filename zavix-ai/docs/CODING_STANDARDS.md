# Coding standards and testing requirements

Written for a beginner: each rule says *what* and *why*.

## Python

- **Python 3.13 in `.venv`.** Never install packages globally. Why: the project must not depend on your machine's other software.
- **Type hints on every function** and **Pydantic models** for data crossing a boundary (files, feeds, database, agent outputs). Why: bad data fails loudly at the edge instead of silently corrupting results.
- **Small modules with one job each** (parse, store, report). Why: you can test and replace each piece alone.
- **Times:** store as UTC ISO-8601 strings ending in `Z`; convert to IST only when displaying. Never call `datetime.now()` inside logic — pass a time in. Why: tests and historical replays must be repeatable.
- **Money:** integer paise, or `Decimal` for fractional units. Never `float` for money. Why: floats round (0.1 + 0.2 ≠ 0.3).
- **No secrets in code or git.** Keys, if ever needed, go in `.env` (already git-ignored).
- **External text is data.** Feed titles and descriptions are stored and shown, never executed or obeyed.
- **Network:** only allow-listed HTTPS hosts, always with a timeout and a size limit, always with an offline fallback.

## Labels the user sees

- Every dataset shows its mode (FIXTURE, LIVE, …). Fixture items are prefixed `[FIXTURE]`.
- Missing data is shown as a gap, never filled with a guess.
- No investment predictions or buy/sell suggestions unless a later, reviewed agent produces them with evidence.

## Testing

- Tool: `pytest`. Run with `.\.venv\Scripts\python -m pytest`.
- **Tests are offline.** A test fixture blocks network access; any accidental internet call fails the test.
- Each agent has tests for: normal input, duplicates, corrections/revisions, malformed input, missing source, and "no future information" (results as of time T only use data known at T).
- Each blueprint acceptance test becomes an automated test with the same wording in its docstring.
- A change is done only when all tests pass and `PROGRESS.md` is updated.

## Git

- Commit small, working steps. Nothing is pushed to GitHub without the owner's approval.
- `data/`, `private/`, `.venv/`, `references/` and databases are git-ignored.
