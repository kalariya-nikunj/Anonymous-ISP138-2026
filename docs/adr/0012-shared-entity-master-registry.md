# A shared Entity Master Registry with issuer/security separation; ambiguous mentions are never guessed

Companies, business groups, institutions, countries, sectors, commodities, currencies and indices are Entities in a central Entity Master Registry, designed as a shared GFAC component rather than GNDA-private data. Each Entity has a stable internal ID. External identifiers (ISIN, NSE symbol, BSE code, SEC CIK, LEI, Wikidata ID, foreign symbols) are attached at the Entity or Security level with validity periods, and unknown identifiers stay null. A Company is an issuer that may have several Securities. Renames, mergers, demergers and symbol changes are kept as validity periods and predecessor/successor links. Business Group, parent and subsidiary relationships are explicit and evidence-backed, and a mention is never spread across them automatically. Every Entity linked to an Event has a role (Primary Subject, Participant or Mentioned) and cites its evidence. A mention that deterministic resolution cannot settle, and that Gemini cannot settle with enough supporting evidence, becomes an Unresolved Mention for human review.

We chose this because downstream portfolio Agents will turn entity links into personal alerts: a wrong link alerts a user about a stock they don't hold, so precision beats recall. Keeping issuers and securities separate also lets later Agents map Demat holdings (by ISIN) to Events without GNDA ever seeing those holdings.

## Consequences

- Unresolved Mentions never trigger portfolio matching or personalised alerts.
- When the Occurrence Date is uncertain and the Entity changed structure around it, the mention stays unresolved rather than picking a successor.
- Identical ticker symbols on different exchanges are never assumed to be the same company. Foreign developments are never assigned to Indian stocks automatically.
- No Person entities in v1. People appear only in attributed source text, and their institutional actions link to the Institution or Company.
