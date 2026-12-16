# contracts/ (shared: changes need approval from both Nikunj and Aaryan)

Contract version **1.1.0**. Human-readable source: `docs/API-CONTRACTS.md`.

| File | What |
|---|---|
| `api.schema.json` | JSON Schema 2020-12 for every web API type in `$defs`: `EventCard`, `EventDetail`, `SourceRow`, `SubmitDecision`, the response wrappers `EventsPage` and `EventDetailResponse`, and the rest. Objects are closed to catch drift |
| `event-document.schema.json` | Downstream Event Document, one per Event version. Open to unknown optional fields and unknown Event Types (ADR-0014) |
| `notification.schema.json` | Notification Outbox record |
| `fixtures/*.json` | **Synthetic** API responses. All have `meta.synthetic=true`, which always forces the DEMO badge. Fictional names, `example.org` links, no real publisher content |
| `examples/*.json` | Synthetic downstream examples |

Checked by `collector/tests/test_contracts.py` (`uv run pytest collector/tests/test_contracts.py`):
- every fixture validates against its type, including date-time formats;
- drift (floats for money, impact wording, undefined statuses, undocumented fields, missing fields) is rejected;
- no fixture claims LIVE data.

**TypeScript types:** generate them inside `web/` from `api.schema.json` with a pinned dev dependency, such as `json-schema-to-typescript` (ticket GNDA-013). Never hand-copy the types.
