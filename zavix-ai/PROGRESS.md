# PROGRESS

## Session 1 · 18 Dec 2026 · Phase 0 setup + Agent 01 (Global Event Intelligence)

### Completed

- Read `CLAUDE.md`, the blueprint, `references/prototype.html` (dark glass UI, ~95 JS functions, random price ticks to be replaced later), both sketches, and the course repository (spec-first, acceptance tests, Pydantic, offline tests, data permission checks).
- Environment checked: Windows 11, Python 3.13.5 (also 3.11), Git 2.52, Node 25.9. **About 0.4 GB RAM free** at inspection, so no local AI model is planned for now.
- Project structure, [plan](docs/PLAN.md), [coding standards](docs/CODING_STANDARDS.md), [data permission register](docs/DATA_PERMISSIONS.md), [decision record 0001](docs/decisions/0001-agent01-storage-and-dedup.md).
- `.venv` with Python 3.13; dependencies: pydantic, defusedxml (safe XML), pytest. All free/open source.
- Shared core: UTC/IST helpers, hashing, the agent result contract (facts / inferred effects / predictions kept separate).
- **Agent 01 built**: safe RSS parser, SQLite store (runs, events, versions, observations, rejected items), fixture collector, optional live collector (all sources off), IST digest in Markdown and JSON, `zavix-events` command, demo.
- Feed URLs and usage conditions verified on 18 Dec 2026:
  - Federal Reserve: public domain with citation → may be enabled after your approval.
  - RBI: website policy prohibits caching and deep links without written permission → **kept off**; RBI is fixture-only.

### What works without AI

All of Agent 01: collection, deduplication, version tracking, timestamp checks, coverage gaps, digest, "what changed" word-diff, keyword tags (clearly labelled as keyword matches, not analysis).

### Tests run

`.\.venv\Scripts\python -m pytest` → **41 passed** (offline; network is blocked inside tests). Covers:
- Blueprint acceptance: 5 reposts of one Fed statement → 1 event; a correction supersedes it, original kept.
- Old text re-sent after a correction does not undo it.
- Repeat imports change nothing; out-of-order imports refused.
- Invalid, missing, zone-less and future timestamps.
- Malformed items, broken XML, entity-expansion and external-entity XML attacks.
- Unavailable sources; live failures fall back to stored data; disabled sources are never contacted.
- Historical digest uses only what was known at that time (no future information).
- Empty database → "no data", not an invented story. Stale sources flagged.

Demo: `.\.venv\Scripts\zavix-events demo` → digests in `data\reports\` (04:30 IST shows the original; 07:00 IST shows the correction and excludes the 08:30 IST release).

### Session 1b · Fed live feeds enabled (owner approved)

- `fed_press_all` and `fed_press_monetary` switched on in `config/sources.toml`. RBI stays off.
- First real fetch (18 Dec 2026, 14:31 IST): both feeds OK, 30 distinct releases; 5 items appearing in both feeds were merged as repeats.
- Problem found on real data: the first-ever fetch made months-old releases look like overnight news. Fixed: the digest now lists them in a compact section "2b. Older releases seen for the first time". Live digest: 3 new, 27 older.
- Tests now force every source off, so they never depend on your live settings and stay offline. **42 passed.**
- Your live database is `data\event_intel.db`; the live digest is `data\reports\live_digest.md`.

### Session 1c · Owner's media reference lists added

- Read the two owner-supplied PDFs (35 global and 5 Indian outlets). Created [docs/MEDIA_SOURCES.md](docs/MEDIA_SOURCES.md): each outlet mapped to the drivers it covers and the official source that would confirm its stories.
- Rules adopted: media = lead, not fact; stock calls and broker targets = opinion, never a trade trigger; no outlet enabled until its terms are checked and you approve; wire copies count as one source.
- Code: sources now have a `kind` (official / media / aggregator). Items carried only by media are labelled "MEDIA REPORT - unconfirmed" in the digest and JSON. No media source is enabled. **43 tests passed.**

### Session 1d · Official sources checked

- Checked feed lists, terms pages and robots.txt for ECB, SEBI, US FDA, US EIA, Bank of Japan, PIB, NSE, BSE and OPEC. Full table in [docs/DATA_PERMISSIONS.md](docs/DATA_PERMISSIONS.md).
- **ECB: ready to enable** (free use with citation; feed parses cleanly).
- **SEBI: on hold** until its website policy is found; feed works and now parses (date-only dates supported and flagged).
- **FDA:** content is free, but its bot protection refused our client → off, manual reading only. **EIA:** robots.txt disallows its feeds → off.
- **BoJ:** no feed found. **PIB, NSE, BSE, OPEC:** they block automated checks → need a manual check in a browser.
- Rule adopted: a site that blocks automated clients is treated as not permitted for automated collection; we never disguise or bypass.
- ECB, SEBI and FDA added to `config/sources.toml`, all **off**. **46 tests passed.**

### Session 1e · ECB enabled (owner approved)

- `ecb_press` switched on. Live fetch at 14:59 IST: ECB 15 new releases; Fed feeds re-read with 0 new / 35 repeats, which confirms deduplication on real data.
- Live digest now: 6 new (incl. ECB monetary policy decisions and press conference), 39 older first-seen, 4 gaps (RBI ×2, SEBI, FDA never collected - all intentionally off).
- Live sources on: Fed (2 feeds), ECB. Everything else off.

## Session 2 · 18 Dec 2026 · Agent 02 (India Impact Analyst)

### Completed

- Rule map [config/india_impact_map.toml](config/india_impact_map.toml) v2026-12-18.1: 4 drivers (crude oil, Fed decision, RBI decision, USD/INR), 22 sector rules. Each rule has a mechanism, conditions that could make it wrong, and what to check. Status: untested hypotheses.
- Code in `src/zavix/agents/india_impact/`: validated inputs, deterministic analysis (Decimal percentages, materiality thresholds), Markdown report, shared agent contract (effects go in `inferred_effects`; `predictions` always empty), `zavix-impact` command.
- Rules built in: media-only signals are withheld; a "surprise" needs a timestamped consensus forecast, otherwise directions are "unclear"; missing yield/FX data is listed, never assumed; drivers nobody checked are gaps, not "quiet".
- Six synthetic scenarios in `fixtures/india_impact/` covering the blueprint's Milestone 1 gate: Fed decision, crude shock (and fall), false rumour, revision, quiet day.

### Tests run

`.\.venv\Scripts\python -m pytest` → **68 passed** (22 new). Includes the blueprint acceptance test: a crude surge gives producers a tailwind, refiners mixed, oil marketing companies a headwind and fuel consumers headwinds, so not every oil company benefits.

### Known gaps (Agent 02)

- Inputs are hand-written signal files; Agent 01 events are not yet turned into signals automatically (Milestone 3).
- No price or FX data source: crude and USD/INR moves need a permitted data source (or manual entry, labelled MANUAL).
- The rule map is expert judgement, not evidence. It must be back-tested against history before any direction is trusted (blueprint forecast evaluation).
- Sector level only; no company mapping until instrument IDs exist (Milestone 0 remainder).

### Next milestone

Agent 03 (Portfolio & Risk), which needs the Milestone 0 remainder first: instrument IDs, synthetic sample lots and watchlists. Its acceptance test: a watched stock has no weight in portfolio P&L; unknown exposure stays unknown.

## Session 3 · 18 Dec 2026 · Milestone 0 groundwork for Agent 03

### Completed

- `core/money.py`: rupees ↔ whole paise, refuses floats and sub-paisa amounts; Indian grouping (₹1,23,45,67,890.12).
- `core/clock.py`: system, fixed and replay clocks. The replay clock can't go backwards or past its end, so a replay can't see the future.
- `portfolio/`: instruments (ISIN check-digit validation, dated NSE/BSE symbols, rename history, no double-booked symbols), books (manual / paper / clone), purchase lots (exact decimal quantities, paise, fees, "incomplete basis" for imported averages), watchlists (no quantity column at all), all-or-nothing imports that record mode, time and purpose.
- Database-level guards: manual lots can't enter a paper book; manual books can't hold virtual cash; negative money or zero quantity refused.
- Synthetic sample: 6 fictional instruments (ISIN country code `ZZ`, unassigned), sectors matching Agent 02's map, one unknown-sector company, one fund with fractional units, one imported old average, a practice book with ₹10,00,000 virtual cash, and a watchlist. Loaded into `data\demo\portfolio_sample.db`, kept apart from future real records.
- `zavix-portfolio` command: `load-sample`, `show`, `resolve`.

### Tests run

`.\.venv\Scripts\python -m pytest` → **116 passed** (48 new). Includes: ISIN check digits (incl. published real examples), symbol renames by date, book separation enforced by the database, exact holding sums and averages, incomplete basis kept unknown, unknown sector kept unknown, watchlists not holdings, failed import leaves nothing behind.

### Known gaps

- No command yet to enter your real holdings (planned with Agent 03, with a confirmation step).
- No corporate actions (splits, bonuses) and no trading calendar yet.
- No prices, so no market value or P&L. Needs a permitted data source or manual price entry labelled MANUAL.

### Next milestone

Agent 03 Portfolio & Risk: join Agent 02's sector notes to holdings and watchlists; concentration by sector with unknown kept unknown; acceptance test "a watched stock has no weight in portfolio P&L".

## Session 4 · 18 Dec 2026 · Agent 03 (Portfolio & Risk)

### Completed

- `src/zavix/agents/portfolio_risk/`: valuation in paise (rounded once per holding), unrealised P&L only where the cost basis is complete, weights and sector concentration over priced holdings only (with a stated count), stale-price flags, prices dated after the report ignored.
- Risk profiles in [config/risk_profiles.toml](config/risk_profiles.toml): conservative / balanced / aggressive ("high risk, high reward"), with separate limits for single holdings, sectors and unknown-sector share.
- Join with Agent 02: sector notes matched to holdings (with weight) and to watched-only stocks (no weight). Unknown-sector positions are listed as "could not be checked", never matched.
- Sell-now vs hold-six-months table using the user's own what-if percentages; labelled as assumptions; fees, taxes and dividends excluded.
- Price files must say SYNTHETIC or MANUAL; LIVE is refused (no permitted live source).
- Real holdings: `zavix-portfolio import <file>` previews first and writes to `data\portfolio.db` only with `--yes`; SYNTHETIC files are refused; duplicates refused with nothing written. Template in `docs/templates/`.
- `zavix-risk` command: `report`, `demo`.

### Tests run

`.\.venv\Scripts\python -m pytest` → **137 passed** (21 new). Blueprint acceptance: changing a watched stock's price leaves totals, P&L and weights unchanged; an unknown-sector holding stays in its own bucket and is never matched to a sector note.

### Known gaps (Agent 03)

- No real price source; prices come from SYNTHETIC or MANUAL files.
- Tax, fees and dividends not in sell/hold comparisons (tax rules need verified, versioned rules - Milestone 4).
- Funds have no look-through, so they count as unknown sector (Agent 05).
- No corporate actions yet: a split would distort quantity vs price.
- Weights are rounded to 0.01% and may not add to exactly 100.00% in every case.

### Next milestone

Agent 04 Evidence Reviewer, the last of the four research agents: independently check sources, timing, unsupported numbers and contradictions in the outputs of Agents 01-03, and release, qualify or withhold each claim. Acceptance: reject a fabricated citation, a future filing and an unsupported confidence percentage.

## Session 5 · 18 Dec 2026 · Agent 04 (Evidence Reviewer) - Milestone 1 research agents complete

### Completed

- `src/zavix/agents/evidence_review/`: claims, evidence registry and 11 rules. Verdicts: release / qualify / withhold / reject (the worst finding decides).
  - Reject: citation not found; evidence first seen after the claim time; evidence dated after the claim time; confidence/probability percentages.
  - Withhold: no citation; only another agent's output; numbers not in the evidence and not derivable from it (percentage changes are recomputed); predictions (no back-tested forecast record yet).
  - Qualify: cites a superseded version; media/aggregator only; inferred effects (untested rule map); contradictions between claims.
  - Copies of one story count as one independent source.
- Adapters turn Agent 01 digests and Agent 02 reports into claims. Agent 01 evidence ids are looked up only in Agent 01's own database.
- Adversarial bundle of 15 synthetic claims in `fixtures/evidence_review/`. `zavix-review` command: `demo`, `bundle`.

### Bug found and fixed during the demo

Agent 02's short description of a Fed release was registered under the release's own evidence id and replaced the real text in the reviewer's lookup, so a correct claim ("12 members voted") was withheld. Now Agent 01 ids can only be answered by Agent 01's database. A regression test covers it.

### Tests run

`.\.venv\Scripts\python -m pytest` → **158 passed** (21 new). Blueprint acceptance: a fabricated citation, a future filing and an unsupported confidence percentage are all rejected. Real outputs: all Agent 01 digest facts released; Agent 02 crude facts released, its 9 sector effects qualified as untested.

### Milestone 1 gate check (blueprint)

"Reproduce a Fed decision, crude shock, false rumour, revision and quiet day from saved inputs. No invented holdings or unsupported claims." → all five reproduced from fixtures (Agents 01-02), holdings come only from records (Agent 03), unsupported claims are withheld or rejected (Agent 04). **Ready for your review.**

### Known gaps (Agent 04)

- Agent 03 outputs are not yet converted into claims (its numbers are local calculations; checking them means recomputing from the database).
- Same-story detection across different links is only by an explicit `root`; no text-similarity matching yet.
- The number check looks for the same value or a percentage change between two stated values; other derived figures (sums, averages) would be withheld.
- Contradictions are found only between claims with the same subject and time.

### Next milestone

Milestone 2 specialists, each standalone: Agent 05 Company & Fund, 06 Technical, 07 IPO, 08 Multilingual assistant. Or Milestone 3 first: an integrated command-line morning report running 01 → 02 → 03 → 04 together.

## Session 6 · 18 Dec 2026 · Milestone 3: combined morning briefing

### Completed

- `src/zavix/briefing/`: runs Agent 01 → 02 → 03 → 04 for one as-of time and writes one report with seven sections: what changed, driver changes, why it may matter to your holdings, portfolio snapshot, what is uncertain, where to verify, held back by the reviewer.
- Agent 01 → 02 link: Fed and RBI rate decisions are read from official releases by narrow keyword rules (decision only; surprise always unknown; ambiguous text gives a gap, not a guess). The RBI repo *auction* release is correctly not treated as a rate decision.
- Review gate: Agent 03 only receives sector notes the reviewer released or qualified; rejected or withheld claims appear only under "Held back".
- Run record (`.run.json`) beside each briefing: agent versions, rule-map version, input file SHA-256 fingerprints, number of collection runs used, counts per verdict.
- `zavix-brief` command (`run`, `demo`) and `scripts/morning_briefing.ps1` (collect + brief in one step; not scheduled).
- Ran on real data: the live Fed + ECB database produced a briefing with 6 new releases, all released by the reviewer.

### Weakness found and fixed

A signal file that cites its own evidence was vouching for itself, so even a made-up evidence id "existed". Evidence from hand-entered (MANUAL) signal files is now marked self-reported and such claims are qualified ("check against an independent source"). Agent 01 evidence ids still can only come from Agent 01's database.

### Tests run

`.\.venv\Scripts\python -m pytest` → **172 passed** (14 new): Fed decision extraction, auction not mistaken for a decision, ambiguous text gives a gap, all four blueprint questions answered, reproducible output, run record contents, review gate blocks a rejected driver's effects, hand-entered data qualified, no future information, works without a portfolio, watched stocks still weightless.

### Known gaps

- No scheduler (Windows Task Scheduler needs your approval).
- No forecast register or evaluation yet - the briefing makes no forecasts, so there is nothing to score.
- ECB decisions are collected but not traced to sectors (no ECB driver in the rule map).
- No crude or rupee data source: those drivers still need hand-entered signal files.
- Agent 03's numbers are not reviewed by Agent 04.
- Blueprint "first useful result" metric (is it faster than reading the feeds?) not measured yet - needs you to use it for a while.

### Next milestone

Your choice: Milestone 2 specialists (Agent 05 Company & Fund first), or schedule the morning briefing (needs approval), or a price/FX data source decision.

## Session 7 · 18 Dec 2026 · Agent 05 (Company & Fund)

### Completed

- `src/zavix/agents/company_fund/`: company results (YoY, QoQ, EBITDA margin and change in bps, net profit swing, restatements with before/after values), shareholding changes (promoter stake, pledges, FII/DII), trailing P/E only from four consecutive quarters and a dated price (inputs listed as valuation assumptions), peer margin median (needs at least 2 peers).
- Funds: latest factsheet known at the as-of time; freshness limit 45 days from the portfolio date; stale → current exposure unknown, old holdings shown only as labelled history; partial disclosure flagged; mandate checks; overlap with direct holdings (by ISIN) and between funds (only when both are fresh and complete).
- Thresholds in [config/fundamentals.toml](config/fundamentals.toml). Synthetic data in `fixtures/company_fund/` (fictional companies and funds, restated quarter, future-filed quarter, three factsheets).
- Each result carries an evidence id (`RES:...`) for later review by Agent 04.
- `zavix-fundamentals` command: `report`, `demo`.

### Tests run

`.\.venv\Scripts\python -m pytest` → **192 passed** (20 new). Blueprint acceptance: on 5 Dec only the August factsheet (96 days old) is known, so the index fund's current exposure is unknown; on 18 Dec the new factsheet (18 days old) gives a full look-through. Also: restatement changes trailing EPS from ₹54.50 to ₹53.70 only after it is filed; a future-filed quarter is invisible; P/E needs four quarters and a price; impossible shareholding rejected.

### Known gaps (Agent 05)

- No real data source for results, shareholding or factsheets (NSE/BSE filings and AMFI portfolio disclosures need terms checks; NSE/BSE block automated access).
- Agent 03 does not yet use the fund look-through (funds still count as unknown sector there).
- Agent 04 does not yet review Agent 05's numbers.
- Peer comparison uses only EBITDA margin; no balance-sheet items, cash flow or institutional (mutual fund) holdings changes yet.

### Next milestone

Agent 06 Technical analyst (needs a permitted price-history source or synthetic bars; TA-Lib licence check first), Agent 07 IPO, Agent 08 Multilingual assistant.

## Session 8 · 18 Dec 2026 · Agent 06 (Technical)

### Completed

- `src/zavix/agents/technical/`: bar cleaning (invisible until received, incomplete bars ignored, impossible bars rejected, corrected bars use the later version), split/bonus adjustment (prices ÷ factor, volume × factor, raw kept), gap classification (recorded action / looks like an unrecorded split / unexplained), SMA 20/50/200 and trend state, weekly trend from complete weeks, volatility, ATR, Cutler RSI, 52-week range on adjusted prices, unusual volume, circuit hits, swing support/resistance, 5-pattern candlestick library with definitions and frequencies, side-by-side comparison with Agent 05.
- Pure Python with exact Decimal maths; formulas documented in `indicators.py`. TA-Lib not used (Windows C-library install; can be compared later).
- Synthetic history from `scripts/make_technical_fixture.py` (fixed seeds; a test proves the saved fixture is byte-identical to a fresh run).
- `zavix-technical` command: `report`, `demo`.

### Problems found and fixed in the demo

The first synthetic data opened the split day at the pre-split price (a bar that could never exist), which put an impossible ₹742 high into the adjusted 52-week range; and smooth price paths gave nonsense statistics (190 dojis in 304 days, 0% volatility). The generator now opens at the new level after a big jump and adds fixed-seed noise.

### Tests run

`.\.venv\Scripts\python -m pytest` → **217 passed** (25 new). Blueprint acceptance: a recorded 1:5 split (raw −79.75%, adjusted +1.23%) is "not a collapse"; a −78% drop with no record is "unexplained" and nothing is adjusted; an exact −50% drop with no record is "looks like a 1:2 split - check, NOT adjusted"; the in-progress 18 Dec bar is ignored. Indicators checked against hand calculations; every pattern has a positive and a negative example.

### Known gaps (Agent 06)

- No permitted price-history source (NSE/BSE data products are commercial; daily files need a terms check).
- No exchange holiday calendar: weekdays are assumed to be sessions.
- Only daily bars (no intraday); patterns are 5 of the blueprint's target of 100+ and have no measured usefulness.
- Circuit detection needs a known price band per instrument.
- Not yet in the morning briefing or reviewed by Agent 04.

### Next milestone

Agent 07 IPO analyst, then Agent 08 Multilingual assistant - the last two Milestone 2 agents.

## Session 9 · 18 Dec 2026 · Agent 07 (IPO)

### Completed

- `src/zavix/agents/ipo/`: offer-document versions (latest filing at the report time wins; changed terms listed), status from dates (upcoming / open / closed / listed - replaces the prototype's random states), fresh vs offer-for-sale split, uses-of-funds check, market value / P/E / price-to-sales at the top of the band, peer median from the document, minimum application in ₹, latest subscription by category with its age, risk flags (offer-for-sale share, uses not adding up, loss-making, promoter stake below 51%, expensive vs peers, SME differences), document risk factors.
- Listing scenarios: user percentages only, and only before listing.
- Grey-market quarantine: one function counts quotes; no analysis code reads a premium (checked by a test that inspects the source); the report never shows the numbers.
- No real applications; the report links SEBI's external ASBA guide. Practice applications belong to the Milestone 4 simulator.
- Thresholds in [config/ipo.toml](config/ipo.toml). Synthetic data in `fixtures/ipo/ipos.json`. `zavix-ipo` command: `report`, `demo`.

### Tests run

`.\.venv\Scripts\python -m pytest` → **238 passed** (21 new). Blueprint acceptance: before the addendum the issue shows ₹300-320, lot 46, P/E 40.00; after it, ₹290-305, lot 49, P/E 38.13, minimum ₹14,945, and the changes are listed. Setting every grey-market premium to -999 and adding a ₹5,000 rumour changes no status, flag, scenario or figure.

### Problem found and fixed

The first demo produced "what if it lists at -10%" rows for an issue that had already listed. Scenarios now stop at listing.

### Known gaps (Agent 07)

- No real data source: offer documents (SEBI/exchanges) and subscription data (exchanges) need terms checks; exchange sites block automated access.
- No basis-of-allotment or anchor-investor details; no lot-size category rules (e.g. small/big NII).
- Practice applications and allotment simulation wait for the Milestone 4 simulator.
- Not yet in the morning briefing or reviewed by Agent 04.

### Next milestone

Agent 08 Multilingual assistant - the last agent.

## Session 10 · 18 Dec 2026 · Agent 08 (Multilingual assistant) - all eight agents built

### Completed

- `src/zavix/agents/assistant/`: language-neutral answers built from the reviewed briefing (only released or qualified claims), rendered in English, Hindi, Hinglish or Gujarati from `config/assistant_phrases.toml`. Amounts, dates (one format: `2026-12-18 07:00 IST`), percentages, links and evidence ids are formatted once and inserted unchanged in every language; caveats are translated by code; publisher titles and sector names stay in their original English (stated in the answer).
- Topics: what changed, driver changes, portfolio, impact on holdings (watched stocks labelled "no weight"), risk warnings, what is uncertain (gap details passed through in English, labelled), summary, help. Concise (3 per section) and detailed views.
- Language detection by script (Devanagari, Gujarati) and Hinglish word list; topic detection by keywords in all four languages. Order requests are checked first and always refused.
- Agent 03 now also keeps its risk warnings as data (kind, subject, weight, limit) so they can be translated.
- `zavix-ask` command: `ask`, `demo`.

### Tests run

`.\.venv\Scripts\python -m pytest` → **276 passed** (38 new). Blueprint acceptance: the detailed summary in all four languages has identical multisets of ₹ amounts, percentages, dates and citations and the same number of caveats, and each caveat appears in that language's words; buy/sell/order requests in all four languages (9 phrasings) get only the refusal; a source scan shows the assistant has no database or write calls. Also: every language has every phrase with the same slots; withheld claims (5 in the test) never appear and are counted as held back.

### Known gaps (Agent 08)

- **Hindi, Hinglish and Gujarati phrases are drafts** written without a native-speaker review - please correct `config/assistant_phrases.toml`.
- Keyword-based understanding: unusual phrasings fall back to the help message. No free-form conversation (no AI model; optional free-tier model only after approval, with this as the fallback).
- Publisher titles, sector names and gap details are not translated.
- Answers only cover the briefing (Agents 01-04); Agents 05-07 outputs are not yet available to the assistant.

### Milestone status

Milestone 1 (four research agents) and Milestone 2 (four specialists) are built, each tested on its own. Milestone 3 briefing runs Agents 01-04. Next options: bring Agents 05-07 into the briefing and the reviewer; Milestone 4 ledger and paper-trading simulator; or Milestone 5 local website using the prototype's design.

## Session 11 · 18 Dec 2026 · Agents 05-07 connected

### Completed

- **Reviewer (Agent 04):** now also re-derives *ratios* (e.g. a margin = EBITDA ÷ revenue); accepts an agent's **calculation record** (inputs listed) only with the warning "computed by the agent; the reviewer did not recompute it", rejects it if any input is missing or from the future, and never counts it as an independent source. Percentage checks use a sorted list (fast) and are switched off for long price series, where some pair would "explain" almost any percentage.
- **Evidence for the specialists:** filings, shareholding, factsheets, prices, daily bars, corporate actions, offer documents and subscription figures are registered as evidence; grey-market quotes never are.
- **Briefing:** runs Agents 05, 06, 07 (optional files), reviews every claim from every agent together, adds three sections, limits company and chart notes to held or watched stocks, records all seven agents and input fingerprints.
- **Agent 03 fund look-through:** a fund with a fresh factsheet whose exposure claim passed review is split into sectors (rounding remainder to "unknown"); a stale factsheet is never passed, so the fund stays unknown.
- **Assistant (Agent 08):** new topics - company results & funds, charts (including "split, not a collapse" / "unexplained move" / "looks like a split - check"), IPOs (status, terms, corrected documents, grey-market count only) - in all four languages (76 phrases each). Any "apply" request is refused as an order.

### Problems found and fixed

- The reviewer held back two chart summaries because my wording said "**52**-week range" and 52 is not in the evidence. Reworded to "range over the last year".
- The reviewer held back the "looks like a 1:**2** split" note: the 2 was not in Agent 06's calculation record. Added.
- Spotted before it caused harm: pairwise percentage checks on 1,200 close-together prices would have accepted almost any figure. Limited to small evidence sets.

### Results on the demo data

30 claims released, 23 qualified (mostly "computed, not rechecked"), 0 held back. With the fresh index-fund factsheet: paints exposure 61.95% (61.48% direct + 0.47% through the fund), the unknown-sector warning disappears (about 16% < 20%), and the fund appears in the paint, upstream and IT sector notes. Removing the fresh factsheet puts everything back exactly (unknown 20.69%).

### Tests run

`.\.venv\Scripts\python -m pytest` → **301 passed** (25 new): every agent reviewed and none blocked; raw figures released and computed ones qualified; grey market absent from the briefing and all four assistant languages; notes limited to held/watched stocks; fresh look-through vs stale (unknown everywhere); calculation inputs missing or from the future rejected; margins re-derived; long series don't "explain" arbitrary percentages; assistant figures identical across four languages for all agents, with and without a portfolio; new topics and IPO applications refused.

### Known gaps

- The reviewer does not recompute indicators, P/E or look-through itself; those are shown as "not rechecked".
- Company flags and IPO flags are passed through in English in the assistant (labelled); the key chart and fund messages are translated.
- Still no real data sources for results, factsheets, price history or IPO documents.

### Next milestone

Milestone 4: ledger and paper-trading simulator (virtual money only) - or Milestone 5: local website with the prototype's design.

## Session 12 · 18 Dec 2026 · Milestone 5: local website (read-only)

### Completed

- `zavix-web`: a local site at http://127.0.0.1:8765 in the prototype's design. Pages: **Dashboard** (what changed, companies & funds, IPO centre with Open/Upcoming/Closed/Listed filters, what's uncertain with the run record), **Market** (SVG candlestick chart with 50-day average and gap markers, raw vs adjusted note), **Portfolio** (holdings table, sector bars including fund look-through, warnings, watchlist without weight, gaps), **Assistant** (four languages; orders refused). Header strip, search, Hide (privacy blur), data-source pop-up, sidebar.
- The prototype's stylesheet is reused **unchanged** (test compares it line by line); the prototype's known problems are fixed: no fixed user name (local profile in `config/web.toml`), no random price ticks (the moving strip shows reviewed figures with their date and mode), nothing stored in the browser.
- Server safety: 127.0.0.1 only, read-only (other methods 405), Host check against DNS rebinding, no files outside `web/static`, strict security headers, no cookies. Decision record: [docs/decisions/0002-local-website-stack.md](docs/decisions/0002-local-website-stack.md) (no FastAPI/React yet).
- Checked in the browser pane at desktop and phone width; fixed a cut-off menu on phones, wrapping money values, an unclear "2 balanced" label and cluttered IPO notes. No console errors (the security policy blocks nothing the page needs).

### Tests run

`.\.venv\Scripts\python -m pytest` → **325 passed** (24 new): API content (figures, dates, modes, held/watched-only charts, look-through, IPO cards without grey-market figures, assistant answers and refusals), server rules (127.0.0.1, security headers, read-only, foreign Host refused, no path tricks), page rules (no inline scripts, no outside resources, no `innerHTML`/storage), stylesheet identical to the prototype. Tests now allow network connections to this computer only.

### Known gaps

- Read-only: no paper orders, manual lot entry or approvals in the site yet (Milestone 4).
- The briefing is computed once when the site starts; restart it to refresh.
- No exchange calendar; no real price or document sources (unchanged).
- Lighthouse-style accessibility audit not run; keyboard use works for buttons and links but the chart has only a text label.

### Next milestone

Milestone 4: ledger and paper-trading simulator, then its pages in this site.

## Session 13 · 18 Dec 2026 · Upload, then Milestone 4: paper-trading simulator

### Upload to GitHub (owner's request)

All work was pushed to the shared team repository **Anonymous-ISP138-2026**, inside a new `zavix-ai/` folder on `main` (commit `b3005f2`), on top of the team's latest commit. Verified before pushing: 146 files added, 0 changed, 0 deleted, nothing outside `zavix-ai/` touched, no secrets, no private folders (`data/`, `references/`, `.venv/` stay local). Normal fast-forward push, no force. The repository is **public**. Because the local project sits at the top level while GitHub has it in `zavix-ai/`, later uploads must repeat the same folder method (a plain `git push` would be refused).

### Simulator completed

- `src/zavix/paper/`: double-entry ledger in paise (every entry balances per asset; balances are always computed from postings), orders (market, limit, stop, stop-limit, trailing; day or GTC), **reservations** of cash and units at placement, idempotent request keys, approval mode with expiry, kill switch, buy-side size limits rechecked at fill, stale-price and unsupported-order refusals, replay clock that never goes back, split handling (units × factor, same cost; open orders on that stock cancelled on the ex-date), FIFO lots, clones of the manual book (copied once at original cost, snapshot valuation recorded), reset of one paper book (old history kept), backup/restore with the SQLite backup method, reconcile.
- Fill rules (`rules.py`, pure functions): modelled from daily bars, cautious - market at the open plus slippage, ticks rounded against you; limit fills only when traded through (touch = no fill); a triggered stop fills at the worse open after a gap; nothing fills into a locked circuit; volume cap gives partial fills; trailing stop checks the old trigger before raising it. Illustrative fees in `config/paper_fees.toml`.
- Manual books are protected twice: the program refuses, and a database trigger refuses any order row for a non-paper book.
- `zavix-paper` command; read-only "Practice books" section on the website's Portfolio page.

### Problem found and fixed

My first version applied size limits to **sells** too, so a position already above the limit could not be sold - a risk control that traps you in the risk. Limits now cap only added exposure; a regression test covers it. Also fixed: the clone note showed raw paise and mixed "not copied" with "no price".

### Tests run

`.\.venv\Scripts\python -m pytest` → **362 passed** (37 new). Blueprint checks: every balance reconciles (live and restored copy), duplicate requests make one order and one reservation, a stop gapped through on the −78% crash fills at the worse open, simultaneous sells cannot oversell, blocked funds stop a second buy, the clone never changes the manual lots, reset touches only the chosen book, restore refuses to overwrite silently. Each fill rule is checked by hand (lower-circuit lock, touch-only limit, partial fill, trailing order of events, exact fees).

### Known gaps

- Orders can't be placed from the website yet (needs write requests with CSRF protection).
- No automatic mode, practice IPO applications, tax scenarios or exports yet.
- Backups are **not encrypted** (no encryption in Python's standard library; Windows Home has no BitLocker) - keep them on this computer.
- Fills are modelled from daily bars only: no intraday path, no order book, no exact queue position.
- Fee rates are illustrative, not verified.
- No exchange holiday calendar: a session is any day with bars in the file.

### Next milestone

Owner's choice: website order entry (with CSRF protection), tax scenarios and exports, or a permitted real price source.

## Session 14 · 19 Dec 2026 · Owner's final goal, data-source research, real end-of-day prices

### Owner's goal and decisions

- Goal: enter real Demat holdings, practise buying/selling with virtual money on market prices like Zerodha/Groww, analyse, then act in the real account. Standing rule: **ask before creating any API** (saved to memory).
- Research (official pages only, ~25 sources): no free, legitimate live NSE feed exists without a broker account. Free live streaming is stated by Fyers (Standard), Kotak Neo and 5paisa (account needed); Groww and Zerodha charge for live data. Moneycontrol blocks automated access; TrueData's free tier has no API; Yahoo's terms forbid automated access. Course-repo tools reviewed (Gitleaks, FastAPI, Hugging Face Indic translation models, GitHub Student Pack and others).
- Owner chose **end-of-day prices now, a Demat/broker live feed later**, and approved connecting **Tej HQ** (keyless, read-only) after its terms were checked.

### Completed

- `src/zavix/prices/`: Tej HQ client (HTTPS to api.tejhq.dev only, timeout, size cap, 2.1 s between calls for the 5-per-10-seconds limit, symbol check before any request, exact Decimals), local store `data/market.db` with sync runs, corrections counted, failures recorded with stored data kept, split/bonus conversion (face value 10→2 = 1→5 shares; bonus a:b = a new per b held; unclear records flagged, never guessed), export to the Agent 03 price file and the Agent 06/simulator bars file labelled END OF DAY. `zavix-prices sync | status | export`.
- Price and bars files now accept mode END OF DAY (still never LIVE). Split/bonus wording changed to share counts ("1→2 shares") so a 1:1 bonus is not shown as "1:2".
- Real fetch (19 Dec): RELIANCE, TCS, INFY - 272 trading days each up to 18 Dec 2026, 6 requests used. The chart agent runs on the real bars. Real prices stay in `data/` (git-ignored) because Tej HQ's terms forbid publishing raw data.

### Problems found and fixed

- JSON drops trailing zeros (101.70 arrives as 101.7), which could fake a "correction"; prices are now stored in a fixed two-decimal form.
- Old bonuses (2014-2024) were listed as "Adjusted for" although they were before the fetched history; only actions inside the history are exported now.

### Tests run

`.\.venv\Scripts\python -m pytest` → **380 passed** (18 new, all with made-up responses): exact decimals, only the documented endpoints and host, rate-limit spacing, bad symbols refused before any request, unexpected answers rejected, first sync and repeat sync, corrections counted, failure keeps stored prices and shows STALE, export loads in Agents 03/06 and the simulator, split/bonus conversion and flagging.

### Known gaps

- End of day only: no intraday or live prices until a broker data API is approved.
- No scheduled evening sync (Windows Task Scheduler needs approval); run `zavix-prices sync` by hand.
- Website still read-only: entering holdings and placing virtual orders from the website needs a new local API (owner's approval required first).
- Real holdings not entered yet; sector labels for real companies must be added by hand.

### Next milestone

Owner's choice. Likely: (1) website forms for real holdings and virtual buy/sell (needs API approval), (2) evening auto-sync, (3) live data via the owner's broker.

## Session 15 · 19 Dec 2026 · Website trading API (decision 0003, owner approved)

### Approval

Proposal written first ([docs/decisions/0003-website-trading-api.md](docs/decisions/0003-website-trading-api.md)); the owner approved all ten write endpoints, Python's built-in server (no FastAPI) and ₹10,00,000 starting virtual cash.

### Completed

- `src/zavix/web/actions.py`: real holdings (preview, then save; ISIN check digit, symbol clash, whole shares, no future dates), watchlist add/remove, new practice book or clone, order preview on a throw-away copy of the database, place / approve / cancel, process **one trading day per click**, kill switch, reset (exact name required), Tej HQ price sync (real mode only). One change at a time; every change audited in `web_audit`; practice books reconciled after each change; the briefing is rebuilt after holdings or watchlist changes.
- Server: POST only, with this site's Origin, JSON content type, a 32 KB body cap and a secret token that is new on every start (constant-time comparison). Bodies are read before refusing so refusals arrive cleanly on Windows. PUT/DELETE/PATCH/OPTIONS refused. `--read-only` turns all changes off.
- Website: new **Trade** page (practice books, order ticket with check-then-confirm, orders with Approve/Cancel, positions, fills, process-next-day, kill switch, reset), and on the Portfolio page forms to add real holdings, watch stocks and fetch prices. `zavix-web` without `--demo` now uses `data\portfolio.db` and the Tej HQ price files.
- Checked in the browser on the demo: a virtual buy of 5 shares was checked (₹12,316.60 set aside), placed, and filled at ₹2,342.80 on the next processed day; no console errors.

### Tests run

`.\.venv\Scripts\python -m pytest` → **418 passed** (38 new): missing or wrong token, no or foreign Origin, another port, form or text content types, foreign Host, oversized and broken bodies all refused with nothing written; read-only start refuses writes; preview writes nothing; double click = one order; one day per process; approve/cancel/kill switch; manual book never touched; reset needs the exact name; bad orders and bad holdings refused with plain reasons; holdings saved exactly in paise; watchlist add/remove; demo refuses price sync; every write audited.

### Known gaps

- End-of-day prices only, so orders fill one trading day later (like after-market orders); live prices still need a broker API approval.
- Holdings can be added, not edited or deleted, from the website (corrections later).
- The demo database (`data\demo\portfolio_sample.db`) now holds the browser-test order; reset PAPER-1 on the Trade page to start clean.
- Not uploaded to GitHub yet.

## Session 16 · 19 Dec 2026 · Finishing pass and end-to-end testing

### Completed

- `scripts/e2e_check.py`: runs every command-line demo and drives the website over real HTTP, both on the demo and in real mode on a temporary copy (`data\e2e\`) - adding real-format holdings (RELIANCE, TCS), fetching real Tej HQ prices, valuing, cloning, virtual orders, safety refusals. Result: **23 passed, 0 failed** (22 offline).
- CSV exports (`zavix-paper export BOOK`, `export --holdings`; UTF-8 with BOM so Excel shows ₹), checked against hand sums.
- `scripts/evening_prices.ps1` (sync + export in one step; not scheduled).
- [TESTING.md](TESTING.md): the owner's manual test checklist.

### Problems found and fixed

- The demo briefing deleted its events database on every rebuild; on Windows the running website keeps it open, so adding a holding on the demo site would have crashed its refresh. The file is now reused (imports are repeat-safe) and the briefing closes its database connections. Regression test added.
- On real data the badge said **LIVE FEEDS** next to end-of-day prices (the "live" was the news feeds). It now says **END OF DAY PRICES**, and the date line spells out "prices: end of day · news: live official feeds".

### Tests run

`.\.venv\Scripts\python -m pytest` → **420 passed**. End-to-end: 23/23 online. Browser check of the real-data site (dashboard, chart of real Reliance bars, Trade page with a clone): correct numbers, no console errors.

### Still needs the owner's decision

Live prices (broker API), editing/deleting holdings on the website (new endpoints), automatic evening updates (scheduled task), practice IPO applications, tax, encrypted backups. Not committed or uploaded yet - waiting for the owner's manual test.

## Session 17 · 19 Dec 2026 · Expo showcase website (owner approved: Vercel, pipeline API, Supabase login, Three.js)

### Completed

- `showcase/`: premium 3D site with Overview, How it works, Live demo, Trust, Team (QR), Login and Sign-up - see [showcase/README.md](showcase/README.md).
- The real pipeline now has an optional step reporter (`pipeline.run(..., on_step=...)`); `src/zavix/showcase/run.py` runs all eight agents on synthetic data in a fresh temporary folder, stops for human approval, and on approval fills the virtual order - every step with its real timing.
- API (approved): `POST /api/run` (Supabase login checked by the server, 4 KB limit, fixed input choices) and `GET /api/config` (public settings only). Vercel functions in `api/`, settings in `vercel.json` (security headers).
- Trust numbers are measured by `showcase/build_data.py`: 440 tests passing, 23 acceptance tests, e2e 22/22, fact-checker 15/15 known-answer claims (5/5 dangerous ones rejected), 4/4 languages identical (89 figures), median 0.31 s per run, ₹0 per run.
- Checked in the browser: 3D scene, all pages, a live run that stops at "Human approval needed", Approve → "Filled 10 at ₹312.55".

### Problems found and fixed

- A test depended on the time of day (bars stamped with the fetch time looked "future" after noon IST). Fixed.
- A missing bracket broke the site script; layout fixes for narrower screens (hero padding, menu scrollbar).

### Waiting on the owner

Supabase project (URL + anon key), team details and booth number in `site-config.js`, approval to upload, Vercel import. Risk to check on the first deploy: Vercel's Python version (the project asks for Python 3.13).

## Session 18 · 19 Dec 2026 · Synthetic market, all prototype screens, Data Lab (owner approved)

### Decisions

- Reference UI = the original prototype (byte-identical), so the existing terminal was completed rather than copied.
- Owner's data files (top-50 stocks, 25 funds, 18 IPOs) mixed real current figures, real ISINs, named fund managers and grey-market data with generated history. Owner chose "real names, label synthetic": only names, symbols, categories and sectors are kept (`fixtures/market/*names*.json`, `universe.json`); every number is generated. Dramatic edge cases (crash, missing split) stay on fictional companies.
- Approved endpoints: market, funds/SIP, watchlists/alerts, IPO practice, tax simulator, data lab.

### Completed

- `scripts/make_market.py`: reproducible synthetic market (seeded) in the owner's JSON layout plus every agent's format: 50 stocks (15,000 daily bars + fictional edge cases), 250 quarterly results, shareholding, 25 funds (24 factsheets, 2 stale on purpose), 18 IPOs + fictional edge-case IPOs, prices, a portfolio and watchlist, and a synthetic Top-50 index.
- `src/zavix/lab/`: the data lab (scenario, upload with agent validation, regenerate, reset, full run with step timings).
- `src/zavix/web/practice.py`: market and stock detail with agent notes, funds/SIP (practice wallet ₹5,00,000), watchlists, alerts, IPO practice (seeded allotment, synthetic listing price), tax & fee simulator. `web/static/screens.js`: the matching screens in the prototype design.
- `docs/SYNTHETIC_DATA_GUIDE.md`: what synthetic data each agent needs.

### Problems found and fixed

- Agent 07's evidence record lacked its own thresholds ("at least 1.5x the peer median"), so the reviewer withheld 11 true warnings - a latent bug the old test data never triggered.
- Upcoming IPOs were "filed" after the report date and so invisible; the lab's clock was after the open IPO closed; regenerating opened an empty database before loading the new portfolio.

### Tests run

`pytest` → **455 passed**. On the full synthetic dataset all 8 agents run in about 0.7 s; 198 claims reviewed, none held back. Browser: every page loads without errors; the Data Lab scenario change visibly changes the agents' results.

### Known gaps

- Daily data only (the 1D chart is generated 15-minute candles for display; agents use daily bars).
- Fund holdings are drawn from the 50 large companies, so small/mid-cap funds hold large caps in this dataset.
- Not committed or uploaded yet.

## Session 19 · 19 Dec 2026 · Synthetic news desk

- The owner's news file was not imported: it contained invented events about real companies and organisations (regulatory approvals, deals, official statistics) written as genuine reporting, plus grey-market figures.
- Instead `scripts/make_market.py` writes `news.json`: 14 headlines that only describe the generated market (index close, top gainers/losers, sector leaders, 52-week highs, unusual volume, quarterly revenue, open IPO subscription, best fund) plus one labelled deliberate misprint.
- The pipeline (`news=` input) turns each story into a media claim whose evidence holds the true data numbers; Agent 04 checks every headline number. Result: 14 stories shown with "media only, needs official confirmation"; the misprint (+10.81% instead of +3.31%) is held back as an unsupported number.
- Market News tab shows the stories with category filters, sentiment and the reviewer's verdict; the header counts "1 held back".
- Tests: 3 new (verdicts, data-only content, API).

## Session 20 · 19 Dec 2026 · Synthetic indices, flows, ETFs, calendar, replay, calculators, starter account (owner approved all four)

The owner's "market extras" file and `marketDemoEngine.js` were used for their **structure only**. Not used, and why: its real-looking figures (Nifty/Sensex/USD-INR/gold/FII-DII "anchored to Dec 18") would contradict the synthetic stocks; its "Live Demo Feed" random ticker (simulated prices labelled live); its browser-side account (logic outside the agents); its GMP-based IPO calculator.

### Completed

- `scripts/make_market.py` now also writes `indices.json` (Top-50, Next-25 and 6 sector indices computed from the generated stocks, a 20-day volatility reading, breadth, sector heatmap, generated institutional flows), `etfs.json` (8 ETFs with real names as labels; index trackers follow their generated index, with a computed tracking error; ETF bars give Agent 06 charts and make them tradeable), `calendar.json` (75 generated dated events) and `starter.json`.
- Starter account follows the owner's layout (`fixtures/market/starter_layout.json`): 6 holdings, 8-stock watchlist, 2 SIPs, 3 price alerts, 1 IPO application - quantities and dates from the file, all prices synthetic. Seeded once per practice database.
- New read endpoints (approved): `/api/indices`, `/api/etfs`, `/api/calendar`, `/api/replay?step=`, `/api/charges`, `/api/calc`.
- Screens: index strip, breadth and flows on Stocks & Markets; **Replay session** (steps the generated 15-minute candles, Pause/Resume, labelled SYNTHETIC REPLAY, alerts shown as they would trigger); ETFs and Calendar tabs; charges preview inside the order window; SIP/lump-sum calculator; screener presets; search now finds stocks, funds, ETFs and news.

### Tests

`pytest` all passing; practice tests 24 (7 new: indices, ETFs, calendar, replay, charges/calculators, starter account). Browser: every new tab loads; the replay moved RELIANCE from ₹133.20 to ₹133.80; a virtual ETF order was accepted.

### Known gaps

- Calculators use an assumed rate you type in; nothing is a forecast.
- Replay covers the last generated session only (25 candles).
- Not committed or uploaded.

## Session 21 · 19 Dec 2026 · Button check, per-agent testing guide, Agent 08 explained

- **Every button and page was clicked** on a private test copy (`zavix-web --demo --lab-dir data\lab_test --port 8767`, new option; your own `data\lab` untouched): all dashboard tabs, Market (ranges, presets, filters, alert, Take Action), Watchlist, Portfolio, Trade, Assistant (chips, four languages, order refusal) and Data Lab (scenario, run, generate, reset, bad upload refused). No JavaScript errors; every message was a sensible answer or validation.
- Two small problems found and fixed: an empty seed in the Data Lab showed a Python error (`invalid literal for int()`), and generating a market gave no sign of progress for ~20 s. Now: "seed must be a number from 1 to 999999" and a "about 20 seconds" notice. 1 new test.
- Written: `docs\AGENT_TESTING_GUIDE.md` (every command was run first and its real output checked) and `docs\AGENT_08_EXPLAINED.md`.
- Observation (not a bug): the starter portfolio's quantities come from the owner's file but prices are synthetic, so SBIN is 52% of the book and the risk warnings fire. It is a good demo of Agent 03.

## Session 22 · 19 Dec 2026 · Agent 08 becomes a RAG chatbot (owner approved: RAG + rules now, optional browser model later)

- New `src/zavix/agents/assistant/rag.py`: ingestion of the synthetic market + reviewed briefing, 201 chunks (stocks, results, funds, ETFs, IPOs, news, calendar, indices, ranked digests, FAQ), BM25 search with a four-language glossary (`config/chat_glossary.toml`, incl. Hindi/Gujarati stock-name aliases), answers from the existing four-language phrase file (19 new sentence templates), and a **number gate**: an answer is only shown if every number is in the passages it came from.
- Routing (`cli.chat_reply`): orders refused first; named stocks/funds/ETFs/IPOs and market questions use the search; portfolio-level questions keep the reviewed sections; nothing found = honest "not found" (no FAQ filler for off-topic questions).
- Endpoints (approved): `POST /api/chat`, `GET /api/chat/sources`. CLI: `zavix-ask chat "..." [--sources]`. The Assistant page shows sources and the grounding check.
- Withheld claims (the deliberately wrong headline), grey-market quotes and stale-factsheet holdings are never indexed.
- Research and plan for the optional on-device model: `docs\AGENT_08_CHAT_PLAN.md`. **Not built yet** (Phase 2). No model was downloaded: keyword retrieval already passed all 18 test questions in four languages.
- Problems found while testing and fixed: the number gate counted "52" of "52-week" as an invented number; off-topic questions matched the FAQ; Hindi/Gujarati stock names found nothing; a Hinglish "which stock rose" question found the funds list.
- Tests: 37 new in `tests/assistant/test_rag.py`.

## Session 23 · 19 Dec 2026 · Optional on-device AI for Agent 08 (owner approved the downloads and the isolated page)

- Built: Assistant switch "Turn on on-device AI" -> `web/static/ai.html` + `ai.js` (isolated same-site frame, its own security policy: only it may run WebAssembly and reach huggingface.co) running **SmolLM2-360M-Instruct** (273 MB, Apache-2.0) with transformers.js on WebGPU. The runtime files are vendored locally (no CDN): `transformers.min.js`, `ort-wasm-simd-threaded.asyncify.mjs/.wasm` (27 MB). Notices: `docs/THIRD_PARTY_AI.md`. `/api/chat` now also returns `facts` (English passages) for the model to reword.
- Safety net in the page (`aiCheck`): refuses invented numbers, advice/prediction words, invented prose, answers that skip the top fact, half a range, repeats, questions, junk. Falls back to the written answer. Hindi/Gujarati never use the model.
- Problems found and fixed on the way: the "web" build of the library needs a bundler (swapped to the self-contained build); the wrong runtime build was vendored (`jsep` vs `asyncify`); a dropped connection mid-download (3 automatic retries added); Qwen2.5-0.5B gave junk in 16-bit (switched to SmolLM2); the number check alone let invented prose and a wrong "best fund" through (replaced by the stricter rules above); a small bug in my own first range rule.
- Measured: 8 questions -> 4 shown (all correct), 4 refused (all deserved). Honest verdict in `docs/AGENT_08_CHAT_PLAN.md`: safe but of modest value at this model size; it stays optional, off by default.
- Tests: 6 new in `tests/test_web.py` (policies, file types, locked-down page, parent trusts only its frame, and the check run in Node on real model outputs) + 1 in `tests/assistant/test_rag.py`.
- Not done: no chat on the public Vercel showcase (needs a new `api/chat.py` - ask first); no automatic quality score.

## Session 24 · 20 Dec 2026 · Every agent alone, all together, and under changed data

- New `scripts/agents_check.py` (A each agent, B all together on many markets, C six scenarios, D damaged uploads with outcome checks, E chat + 25 website endpoints on every market) and `scripts/make_damaged_data.py` (ten ready-made damaged files for the Data Lab). Result: 8 different generated markets, 6 scenarios and 14 damaged inputs all handled correctly.
- Bugs found by this testing and fixed: (1) the news generator left out numbers that are part of a name ("HDFC Large Cap (Top 100) Fund" on seed 777), so Agent 04 rightly withheld a genuine headline - generator fixed; (2) the page header (value, claim counts) stayed stale after any Data Lab change until a reload - fixed and tested.
- Not bugs (checked, left alone): an impossible bar (high below low) IS rejected by Agent 06 with a reason; a bar from the future is ignored; Agent 02 always shows a Fed note because Agent 01's Fed releases are in the pipeline, so a quiet day is judged by "no oil/RBI note".
- Website, in the browser: Data Lab -> Reset -> Run all agents (7 pipeline agents with timings); Generate seed 99: every screen, the chat and the data agreed and changed (portfolio ₹8.9 lakh -> ₹4.2 lakh, TCS ₹2,870 -> ₹1,488); all 14 pages rendered; scenario change visible; no JavaScript errors.

## Session 25 · 20 Dec 2026 · Upload to GitHub

- GitHub push protection blocked the upload: it flagged `web/static/transformers.min.js` line 40 as a "Mistral AI API key" (a false positive: the line is a list of model class names; shortening an unrelated link did not help, so that edit was reverted). Decision (owner): keep the library out of git.
- The three runtime files are now git-ignored and installed by `scripts/fetch_ai_runtime.py` (pinned URLs, SHA-256 checked, no Node needed). The Assistant page shows "not installed" instead of a broken switch when they are missing; the related tests skip politely.

## Session 26 · 21 Dec 2026 · Stock Market Galaxy navigation (local only, awaiting owner review)

- Built on local branch `galaxy-nav` (from GitHub `main` 73ff4cf). **Not committed or pushed** — waiting for the owner's review.
- New files: `web/static/galaxy.js` (the scene, transition and controls), `web/static/galaxy-config.js` (the seven planets: page, colours, style, text), `web/static/galaxy.css`. Changed: `web/static/index.html` (one stylesheet + one script line), `tests/test_web.py` (galaxy.js added to the allowed-scripts list).
- The intro (`market-world.js`), `app.js`, the pages and `prototype.css` are unchanged. The galaxy starts when the intro dialog closes (finished, skipped or Escape). Choosing a planet clicks the existing nav button, so each page opens through the app's own handler.
- Drawn on Canvas like `scenes.js`: no third-party script, which the security policy (`script-src 'self'`) would block anyway. No invented figures: planet notes are descriptions; the status line shows the page's own data-mode label and IST time; Portfolio shows the priced value already on the page (hidden in privacy mode).
- Extras: "Galaxy view" button next to "Replay intro"; Back returns to the galaxy; Escape or "Skip to workspace" closes it; Tab/arrow keys + Enter; reduced motion shows a still galaxy and opens pages without the warp; lighter particle counts on phones and slow devices.
- Off switch: `<html data-galaxy="off">` in `web/static/index.html`, or add `?galaxy=0` to the address.

### Tests run

- Browser (Playwright, local demo on port 8790): all 7 planets open the right page at 1440×900 and 390×844 (touch); Back returns to the galaxy; keyboard opens Market; reduced motion works; `?galaxy=0` removes it. Screens checked at 375, 390, 768, 844×390 landscape, 1440 and 1920 wide.
- `pytest`: 509 passed, 1 skipped, 1 failed — `test_design_is_the_prototype_stylesheet_unchanged` needs `references/prototype.html`, which is not in this checkout (it is in the owner's main folder); `prototype.css` is unchanged.
- One 404 in the browser console (`transformers.min.js`) also happens with the galaxy off: the optional AI runtime is not installed in this checkout.

### Known gaps

- Not yet checked on a real phone or on the hosted (Vercel) build; device-tilt parallax was not added (it needs a permission prompt on iPhone).

---

## Session 27 · 22 Dec 2026 · Live news video at the top of all seven pages (approved by owner, pushed to GitHub main)

- Owner reviewed a mockup video first, then asked for the same layout on every page.
- The visible page title and the line under it (Advancing / Declining / Unchanged) are gone from the top of every page. The title stays for screen readers. Greeting moved up, buttons moved down, YouTube video between them.
- New files: `web/static/live-video.js` (the video link is the first setting; empty = no player), `web/static/live-video.css`. Changed: `web/static/index.html` (3 lines), `tests/test_web.py`.
- One player is shared by all pages, so it keeps playing when the page changes. It starts after the intro and galaxy close, without sound (browser rule), and does not start by itself with reduced motion.
- Security policy: `https://www.youtube-nocookie.com` is the only outside frame allowed (`src/zavix/web/server.py` and `vercel.json`).
- Local server: connection queue raised from 5 to 64. Windows refused some page files when many loaded at once.

- Responsive fixes in `web/static/market.css`: the dashboard no longer overflows between 841 and 1050px (up to 123px before), the 3D scene no longer adds 1-2px on tablets, and the phone search box no longer touches the logo.

- Phone previews in desktop Chrome (F12 device mode) give YouTube's player the wrong size, so the picture filled only part of its frame. `live-video.js` now compares the size YouTube reports with the frame and corrects the difference. Chrome paints at most 1.3 screen widths of such a player, so in those previews the frame is also made narrower and stays centred. On real screens (1x and true 2x tested) the sizes match and nothing is changed.

### Tests run

- Browser (Playwright, `http://localhost:8790`): all 7 pages at 1440, 1024, 768 and 390 wide: order, 16:9 shape, one player, no added sideways overflow. Playback continues across pages. Reduced motion, `?galaxy=0` and Replay intro checked.
- No sideways overflow on any of the 7 pages at 13 widths from 320 to 1440. Hero buttons and galaxy controls also checked at 320 wide and in phone landscape (844x390).
- `pytest`: only `test_design_is_the_prototype_stylesheet_unchanged` fails, because `references/prototype.html` is not in this checkout; compared by hand with the owner's copy, the stylesheet matches.

### Known gaps

- The link is CNBC Awaaz's 24x7 live stream (changed 23 Dec 2026; running since 24 Jul 2025). It replaced Zee Business's stream, which ended on 23 Dec 2026. If this one ever ends, `live-video.js` needs a new link.
- YouTube refuses to play at `http://127.0.0.1:...`; use `http://localhost:...` for local review.
- Not checked on a real phone or the hosted (Vercel) build.

---

### Known gaps

- Live data: Fed only, fetched by hand (no schedule). RBI needs written permission.
- The default digest time is 07:00 IST today; data fetched later in the day needs `--as-of` set to the current time.
- Only RSS 2.0 is parsed (no Atom). Only Fed and RBI sources; the digest lists everything else as "not monitored".
- No "previous value" extraction (e.g. old vs new policy rate) beyond the word-diff of revisions.
- No rumour detection yet (all current sources are official).
- No scheduler (Windows Task Scheduler needs your approval).
- Nothing committed to git yet.

### Next milestone

After your review of Agent 01: (a) decide on enabling the two Fed feeds; (b) Milestone 0 remainder (instrument IDs, synthetic sample lots, replay clock); (c) Agent 02 India impact analyst with its crude-oil acceptance test.
