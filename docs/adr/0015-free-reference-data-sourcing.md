# Entity reference data comes only from clearly licensed free sources, curated by humans

The Entity Master Registry is built from GLEIF (legal identity, LEIs, ISIN-to-LEI mappings), Wikidata (names, aliases, industry, identifiers), SEC EDGAR (Indian ADR issuers, CIKs), Unicode CLDR (countries, currencies, multilingual names) and RBI lists (banks and financial institutions, with acknowledgement). Every field records source URL, retrieval date, licence, verification status and last review date. ISIN is the primary security identifier for future portfolio matching, but company or security identity is never inferred from an ISIN's structure alone. Free-text Entity resolution uses only a curated, approved alias registry. GLEIF verifies identifiers and is never used to match news text, and only relevant subsets are imported. Sectors use our own GFAC Sector Taxonomy. Importance uses a human-curated Key Entity flag rather than licensed index constituent lists. Weekly refreshes produce a snapshot and diff report that a human approves before material changes apply.

We chose this because no clearly licensed free source covers every NSE/BSE company with tickers or sector mappings. NSE and BSE lists, GICS and index constituent lists are restricted, and OpenFIGI's field-level reuse terms are unclear. Using them anyway would breach the Q6 licensing rules.

## Consequences

- Initial coverage targets about 200–300 important Indian companies plus key global companies, institutions, Business Groups, commodities, currencies, indices and countries. Smaller companies appear as Unresolved Mentions until added. This is a starting target, not a system limit, and the dashboard shows actual coverage.
- OpenFIGI stays disabled pending Terms Review. NSE EQUITY_L.csv is included in the NSE academic permission request, and no restricted NSE or BSE dataset is downloaded or redistributed without permission.
- Wikidata imports are verified against GLEIF where identifiers allow, or against other authoritative evidence (regulated filings, official disclosures). A missing LEI never excludes a legitimate company, and verified identifiers are never silently overwritten.
- The future Portfolio Sync Engine matches holdings by verified ISIN. Unknown securities become pending registration requests and never trigger news matches until resolved. GNDA never receives portfolio data.
