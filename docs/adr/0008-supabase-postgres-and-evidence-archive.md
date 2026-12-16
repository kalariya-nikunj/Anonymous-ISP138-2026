# Supabase Free Postgres as the system of record, with an offline Evidence Archive

GNDA's shared system of record is Supabase Free PostgreSQL, accessed through standard Postgres (psycopg, version-controlled SQL migrations). Supabase-specific features are limited to the authentication layer (invite-only Supabase Auth). The browser never connects to the database. Three separate roles exist: the collector (restricted read/write), the dashboard (read-only, permitted data) and the migration administrator (schema only). Connections are encrypted, and credentials live only in environment variables. To stay inside the free storage limit without losing evidence, tiered retention moves snippets and full text older than 90 days into an encrypted, compressed Evidence Archive on the collector host, tracked by a checksummed manifest. Events, versions, citations and cited Revision metadata stay online long-term.

## Considered options

- **Neon Free**: rejected. Its compute-hour cap (100 CU-hours a month) would be nearly used up by 15-minute cycles alone, and running out stops the database for the rest of the month.
- **Turso Free**: rejected. SQLite dialect, weaker JSON and concurrency support, and no authentication.
- **Postgres on the Oracle VM**: rejected. Vercel would need it exposed to the internet, and it would not exist if the Oracle account cannot be obtained.

## Consequences

- Evidence older than 90 days is kept but not instantly viewable; authorised administrators can retrieve it. Archive integrity is verified before online content is removed.
- Publisher retention restrictions take priority over long-term evidence retention, and every required deletion gets an audit entry.
- Storage is measured every cycle: warn at 70%, archive early at 85%, pause non-essential ingestion at 95%. The plan is never upgraded.
- Supabase Free projects pause after 7 days with no activity, which can only happen if collection and dashboard use both stop.
- Backups (nightly encrypted pg_dump, 7 daily + 4 weekly) live on the collector host, with an optional encrypted copy on a team machine. Host-only backups do not survive loss of the host.
- If Supabase is unavailable, the cycle stops safely and reports the failure. GNDA never silently switches databases.
