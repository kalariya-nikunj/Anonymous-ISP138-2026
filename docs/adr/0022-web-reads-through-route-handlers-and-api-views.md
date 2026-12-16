# The web app reads only through Next.js route handlers backed by permission-filtering `api_*` views

Status: **accepted** by the user on 2026-12-16 (P4), with permission-aware `api_*` views and least-privilege database roles. It binds both developers.

The browser never queries Supabase or Postgres. All data goes through Next.js route handlers under `/api/v1` (see `docs/API-CONTRACTS.md`). They connect server-side with the `gnda_dashboard` role, which can only SELECT from `api_*` views, and with the `gnda_review_api` role. That role has no table privileges and can only EXECUTE the validating functions that insert Review Decisions and Emergency Restrictions.

The `api_*` views are where the Permission Envelope (private display), active Emergency Restrictions, Screenshot-Safe redaction and Data State and freshness are applied. That makes them the single implementation of those read-side rules. The domain rules themselves (verification, Priority, grouping) live only in the Python collector. A `DataAdapter` interface lets the frontend build against synthetic `MockAdapter` fixtures that always say DEMO, then swap to the `PostgresAdapter` without changing the UI.

We chose this because two developers working in parallel on two Claude accounts could otherwise end up implementing permission or Event rules twice, once in TypeScript and once in Python. Two copies would drift, and a drifted permission rule is a licensing breach (ADR-0006, ADR-0014). The views also give a second layer of enforcement behind the route handlers (ADR-0019), and a frozen contract lets frontend work start before the backend exists.

## Considered options

- Use the Supabase client from the browser, with RLS. Rejected: it exposes table structure to the browser and spreads authorisation across RLS policies the frontend developer would have to keep in step with the domain.
- Have the Python collector serve an HTTP API. Rejected: it needs an always-on server, but the collector is run-once (ADR-0007).

## Consequences

- Only Nikunj writes `api_*` views, in migrations. Aaryan reviews any change to them because they are shared contract.
- Route handlers may shape and paginate data but must not reinterpret domain rules.
- The mock adapter can never be used in production unless the public demo is explicitly enabled, and its responses are always labelled DEMO.
