# Event grouping uses explainable rules and sparse text features, not neural embeddings

Articles are grouped into Financial Events by a deterministic pipeline:
1. Detect syndication and near-duplicates (canonical URL, normalised hashes, MinHash/SimHash, wire credits, attribution, Media Owner).
2. Narrow the candidates to Open Events that share resolved Primary Subject or Participant Entities, have a compatible Event Type and fall within a type-specific window.
3. Score with configurable, version-controlled feature weights: entity overlap, Event Type compatibility, material-fact consistency, date proximity, TF-IDF similarity and attribution/syndication relationships.
4. Decide by band: Auto-Attach, Borderline or New Event.

Borderline cases use Gemini only when every piece of content in the request permits third-party AI processing and budget is available. Gemini's suggestions must pass deterministic consistency checks; otherwise a separate Event is created. Unresolved conflicting material facts, compared after normalising units and currencies, always block automatic merging and create a contradiction record for review. Every material decision is stored as a Grouping Decision.

We rejected neural embeddings for v1. Gemini embeddings would send media content our permissions forbid, a local model strains a 1 GB free VM, and similarity scores from embeddings are hard to explain or audit. Sparse TF-IDF with rules runs in a few MB and every score can be shown.

## Consequences

- Quality must be measured, not assumed. A hand-labelled set of 200–300 Article pairs, split into tuning and held-out data, targets merge precision of at least 95% (precision before recall). It reports precision, recall, F1, false merges and false splits, and runs in CI on permitted recorded fixtures. 95% is a target until measured.
- After an Open Event Window closes, automatic attachment stops. Reliable late evidence (official confirmation, material corrections or retractions, delayed filings, independent verified evidence) can reopen and version the Event. Publication delay alone never creates a new Event.
- v1 roundups and live blogs are Related Coverage unless permitted content yields separable, validated occurrence-level facts.
- Replaying the same snapshot, registry, taxonomy and Grouping Policy produces the same decisions, because validated AI decisions are persisted. Identical results across different arrival orders are not promised without explicit reconciliation.
- Local embeddings may be added later as an extra scoring feature if evaluation shows a need and free infrastructure supports it.
