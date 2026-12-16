# contracts/ (shared: changes need approval from both Nikunj and Aaryan)

- `fixtures/*.json`: **synthetic** API responses matching `docs/API-CONTRACTS.md` v1.1.0. Every file says `meta.synthetic=true` and `data_state="DEMO"`. The data is fictional, URLs use `example.org`, and there is no real publisher content. The UI must show the DEMO badge for them.
- Coming in GNDA-003: `api/*.schema.json` (JSON Schema 2020-12 for each response), `event-document.schema.json`, `notification.schema.json` and a validation test that checks every fixture against its schema.
