# Zavix AI

Private research and **virtual-money** practice platform for Indian investors. Runs locally, costs ₹0, connects to no broker or Demat account, and never labels simulated data as live.

Plan: [docs/PLAN.md](docs/PLAN.md) · Progress: [PROGRESS.md](PROGRESS.md) · Rules: [docs/CODING_STANDARDS.md](docs/CODING_STANDARDS.md) · Data sources: [docs/DATA_PERMISSIONS.md](docs/DATA_PERMISSIONS.md)

## Folder map

```
config/                 settings (which sources exist, which are switched on)
docs/                   plan, coding standards, data permissions, decision records
fixtures/event_intel/   SYNTHETIC test feeds for Agent 01 (clearly marked FIXTURE)
src/zavix/core/         shared helpers: time (UTC↔IST), hashing, agent result contract
src/zavix/agents/event_intel/   Agent 01 - Global Event Intelligence
src/zavix/agents/india_impact/  Agent 02 - India Impact Analyst (rules in config/india_impact_map.toml)
src/zavix/portfolio/    instruments, books, purchase lots, watchlists (private, local)
src/zavix/agents/portfolio_risk/  Agent 03 - Portfolio & Risk (profiles in config/risk_profiles.toml)
src/zavix/agents/evidence_review/ Agent 04 - Evidence Reviewer
src/zavix/agents/company_fund/    Agent 05 - Company & Fund (thresholds in config/fundamentals.toml)
src/zavix/agents/technical/       Agent 06 - Technical (settings in config/technical.toml)
src/zavix/agents/ipo/             Agent 07 - IPO (thresholds in config/ipo.toml)
src/zavix/agents/assistant/       Agent 08 - Multilingual assistant (phrases in config/assistant_phrases.toml)
src/zavix/briefing/     Milestone 3 - combined morning briefing (runs Agents 01-04)
fixtures/portfolio/     SYNTHETIC sample portfolio (fictional companies)
tests/                  automated tests (all offline)
web/static/             the local website (prototype.css copied unchanged + app.css/app.js)
src/zavix/web/          website server and view model (read-only, 127.0.0.1)
src/zavix/paper/        paper-trading simulator (virtual money; fees and settings in config/paper_fees.toml)
src/zavix/prices/       real end-of-day NSE/BSE prices from Tej HQ (stored only in data/, never uploaded)
scripts/                PowerShell demo scripts
data/                   your local databases and reports (git-ignored, private)
references/             your original prototype and sketches (read-only, git-ignored)
```

## One-time setup (Windows PowerShell)

Open PowerShell in `D:\Zavix AI`, then:

```powershell
py -3.13 -m venv .venv
```

```powershell
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

## Agent 01 - Global Event Intelligence

What it does, without any AI: reads official release feeds (offline fixtures for now), stores every release with its link, publication time, first-seen time, version and fingerprint (hash) in SQLite, merges repeat sightings, keeps corrections as new versions, and writes a 07:00 IST morning digest that lists coverage gaps. It makes no predictions.

Run the tests:

```powershell
.\.venv\Scripts\python -m pytest
```

Full demo (tests + replay + opens the digest):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\demo_agent01.ps1
```

Individual commands:

```powershell
.\.venv\Scripts\zavix-events collect-fixtures
```

```powershell
.\.venv\Scripts\zavix-events digest --as-of 2026-12-18T07:00+05:30
```

```powershell
.\.venv\Scripts\zavix-events digest --as-of 2026-12-18T07:00+05:30 --format json
```

```powershell
.\.venv\Scripts\zavix-events sources
```

Live Federal Reserve feeds (switched on 18 Dec 2026; RBI stays off pending RBI permission). Fetch once, then write a digest as of right now:

```powershell
.\.venv\Scripts\zavix-events collect-live
```

```powershell
.\.venv\Scripts\zavix-events digest --as-of (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz") --out data\reports\live_digest.md
```

```powershell
notepad data\reports\live_digest.md
```

## Agent 02 - India Impact Analyst

What it does, without any AI: takes a driver change (crude oil, a Fed or RBI rate decision, the rupee) and traces it through a written rule map, [config/india_impact_map.toml](config/india_impact_map.toml), to Indian sectors. Each sector line says tailwind / headwind / mixed / unclear for operating earnings, why, what could make it wrong, and what to check. Every line is labelled an untested hypothesis. No share-price forecasts and no holdings (that is Agent 03).

Run all six synthetic scenarios (crude surge, crude fall, Fed hold, false rumour, revision, quiet day):

```powershell
.\.venv\Scripts\zavix-impact demo
```

Analyse one scenario, as Markdown or as JSON:

```powershell
.\.venv\Scripts\zavix-impact analyse fixtures\india_impact\crude_shock.json
```

```powershell
.\.venv\Scripts\zavix-impact analyse fixtures\india_impact\crude_shock.json --format json
```

See the same revision scenario before the correction existed (no future information):

```powershell
.\.venv\Scripts\zavix-impact analyse fixtures\india_impact\revision.json --as-of 2026-12-18T06:30+05:30
```

## Portfolio records (groundwork for Agent 03)

Stocks are identified by ISIN (checked digit by digit) with dated NSE/BSE symbols, because symbols can change. Holdings are stored per purchase lot, money in whole paise. Your manual records and virtual practice books are separate: the database itself refuses to put manual lots into a practice book. There are no prices yet, so market value shows "unavailable".

Load the SYNTHETIC sample (fictional companies) into its own demo database, then look at it:

```powershell
.\.venv\Scripts\zavix-portfolio load-sample
```

```powershell
.\.venv\Scripts\zavix-portfolio show
```

Which company had a symbol on a given date (the sample paint company was renamed on 1 Apr 2025):

```powershell
.\.venv\Scripts\zavix-portfolio resolve NSE ZEXCOLOR --on 2024-12-31
```

## Agent 03 - Portfolio & Risk

Values a book from its lots and a price file, shows profit/loss, concentration against a risk profile (`config/risk_profiles.toml`: conservative, balanced, aggressive), matches Agent 02's sector notes to your holdings and watched stocks, and compares selling now with holding six months under **your own** what-if assumptions. Missing prices, unknown sectors and incomplete cost records stay "unknown". Watched stocks never count in totals. Reports contain private amounts and stay under `data\`.

Full demo on the SYNTHETIC sample (crude-surge notes, -15% / 0% / +15% assumptions):

```powershell
.\.venv\Scripts\zavix-risk demo
```

Same report with a different risk profile:

```powershell
.\.venv\Scripts\zavix-risk report --book MANUAL-1 --prices fixtures\portfolio\sample_prices.json --profile aggressive --as-of 2026-12-18T07:00+05:30
```

### Entering your real holdings (optional, stays on this computer)

1. Copy `docs\templates\my_holdings_template.json` to the git-ignored `private\` folder and fill it in (amounts in paise: ₹1,500.00 = 150000).
2. Preview (writes nothing):

```powershell
.\.venv\Scripts\zavix-portfolio import private\my_holdings.json
```

3. If the preview is right, write it to `data\portfolio.db`:

```powershell
.\.venv\Scripts\zavix-portfolio import private\my_holdings.json --yes
```

## Agent 04 - Evidence Reviewer

Checks every claim from the other agents against the evidence it cites and gives each one a verdict: **release** (shown as stated), **qualify** (shown with a warning), **withhold** (not shown until fixed) or **reject** (fake citation, future information or an invented confidence figure). It re-does the arithmetic behind percentages, counts copies of one wire story as one source, and never treats agreement between agents as evidence. Rule-based, no AI.

Review the Agent 01 digest, four Agent 02 scenarios and a bundle of 15 deliberately tricky claims:

```powershell
.\.venv\Scripts\zavix-review demo
```

```powershell
notepad data\reports\review_demo.md
```

## Morning briefing (all analysis agents together)

One local report answering: what changed, why it may matter to your holdings, what is uncertain, where to verify. Order: 01 events → 02 India impact → 05 company & fund → 06 charts → 07 IPOs → **04 reviews every claim from every agent** → 03 portfolio & risk. Fed and RBI rate decisions are read from official releases by a narrow keyword rule (surprise always "unknown"). Only claims the Evidence Reviewer released or qualified reach the main sections; anything withheld or rejected is listed under "Held back". Numbers the reviewer can re-derive from raw evidence are released; numbers that exist only in an agent's own calculation record are shown with "computed by the agent; not rechecked". A fund with a **fresh** factsheet is split into its sectors for the risk and impact sections; a stale one stays "unknown". Company and chart notes cover only stocks you hold or watch. Each run also saves a `.run.json` record (agent versions, input fingerprints, counts).

Optional inputs: `--fundamentals` (Agent 05 file), `--bars` (Agent 06 file), `--ipos` (Agent 07 file). The demo uses all three:

```powershell
.\.venv\Scripts\zavix-brief demo
```

On your real collected data (reads the local database only):

```powershell
.\.venv\Scripts\zavix-brief run --as-of (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz")
```

Collect the enabled feeds and write the briefing in one step (not scheduled):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\morning_briefing.ps1
```

## Agent 05 - Company & Fund Analyst

From filed results, shareholding and fund factsheets (SYNTHETIC or MANUAL files - no free permitted source yet): year-on-year and quarter-on-quarter growth, margins and their change in basis points, restatements, loss/profit swings, promoter stake and pledge changes, peer margin comparison, and P/E only when four consecutive quarters and a price exist (inputs listed). For funds: sector look-through, mandate checks and overlap with your direct holdings - but **a factsheet older than 45 days gives "current exposure unknown"**. Thresholds are in `config/fundamentals.toml`.

```powershell
.\.venv\Scripts\zavix-fundamentals demo
```

The same data on 5 Dec, before the new fund factsheet was published (the old one is stale):

```powershell
.\.venv\Scripts\zavix-fundamentals report fixtures\company_fund\fundamentals.json --as-of 2026-12-05T07:00+05:30
```

## Agent 06 - Technical Analyst

Describes what prices and volumes did, from complete daily bars only: trend (20/50/200-day averages and weekly), volatility, ATR, RSI, 52-week range, unusual volume, circuit hits, support/resistance swing levels and a small documented candlestick library (with how often each pattern occurred - never how "well" it worked). Prices are split-adjusted and the raw price is always shown too. A big one-day move must match a recorded split or bonus; otherwise it is flagged as a collapse or "looks like a split but none recorded - check", and never silently adjusted. Indicators are written in plain Python (formulas in `indicators.py`); TA-Lib is not needed. Settings in `config/technical.toml`.

The synthetic price history is produced by a saved generator, so anyone can recreate exactly the same file:

```powershell
.\.venv\Scripts\python scripts\make_technical_fixture.py
```

```powershell
.\.venv\Scripts\zavix-technical demo
```

## Agent 07 - IPO Analyst

Groups issues like the sketch's tabs (open, upcoming, closed, listed) with the status computed from the document dates. Uses the latest offer document filed by the report time - a corrected document replaces older terms and the changes are listed. Shows issue size split into fresh money (to the company) and offer for sale (to selling shareholders), whether the stated uses add up, market value and P/E at the top of the band against the peers named in the document, minimum application, and the latest official subscription by category. Listing scenarios use **only your own** what-if percentages. Grey-market quotes are counted but never shown as figures and never used. Real applications are outside this project; the report links SEBI's external ASBA guide.

```powershell
.\.venv\Scripts\zavix-ipo demo
```

The same IPO before its corrected document was filed:

```powershell
.\.venv\Scripts\zavix-ipo report fixtures\ipo\ipos.json --as-of 2026-12-05T12:00+05:30 --assume -10,0,10
```

## Agent 08 - Multilingual Assistant

Answers questions in **English, Hindi, Hinglish and Gujarati** from the reviewed morning briefing only: what changed, your portfolio, how the news may affect your holdings, risk warnings, what is uncertain - concise by default, everything if you add "detailed" / "विस्तार" / "વિગત". It uses written templates (`config/assistant_phrases.toml`), not an AI model, and every language shows exactly the same amounts, dates, links and evidence ids. It cannot place, change or cancel orders in any language. The Hindi, Hinglish and Gujarati phrases are first drafts: please correct anything unnatural in that file (keep the `{slots}`).

Indian scripts may not display in older PowerShell windows, so answers can be written to a file and opened in Notepad.

The same summary in four languages, plus an order request (refused):

```powershell
.\.venv\Scripts\zavix-ask demo
```

```powershell
notepad data\reports\assistant_demo.md
```

Ask your own question (here in Gujarati) on the demo data:

```powershell
.\.venv\Scripts\zavix-ask ask "મારી હોલ્ડિંગ્સ પર શું અસર છે?" --demo --out data\reports\answer.md
```

## Local website

The whole system in your prototype's design, in your browser, on this computer only: Dashboard (what changed, companies & funds, IPOs, what's uncertain), Market (candlestick charts), Portfolio (holdings, sectors, warnings, watchlist) and Assistant (four languages). The prototype's stylesheet is reused unchanged. Every figure comes from the reviewed briefing with its mode and date; the moving strip never shows invented prices; the Hide button blurs amounts; nothing is stored in the browser. The site is **read-only**: no orders, no account links. Your name for the greeting goes in `config/web.toml`.

Start it with the demo data, then open http://127.0.0.1:8765 in your browser (Ctrl+C in the window stops it):

```powershell
.\.venv\Scripts\zavix-web --demo
```

With your real collected data (and optionally your portfolio and the specialist files, same options as `zavix-brief run`):

```powershell
.\.venv\Scripts\zavix-web --as-of (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz")
```

## Paper trading (virtual money only)

Practice books with a double-entry ledger in paise. Orders: market, limit, stop-loss, stop-limit and trailing stop, as day or good-till-cancelled. Placing an order **sets aside** the cash (buys) or the shares (sells), so two sells can never sell more than you own. Fills are **modelled from daily bars** and deliberately cautious: a stop that is triggered is not automatically filled (a gap below it fills at the worse open; a stock locked at its lower circuit has no buyers), a limit price that is only touched does not fill, and thin volume gives partial fills. Fees use **illustrative** rates in `config/paper_fees.toml` - replace them with your broker's. You stay in control: manual or approval mode, a kill switch, size limits for buying (never for selling). Automatic trading is refused. Orders on your manual (real) book are refused by the program and by the database itself.

Replay a fictional autumn that exercises every rule (separate demo database):

```powershell
.\.venv\Scripts\zavix-paper demo
```

Use the sample practice book yourself (amounts in rupees; `--key` is any unique name for the order, so sending it twice does nothing extra):

```powershell
.\.venv\Scripts\zavix-paper setup PAPER-1 --start 2026-09-28
```

```powershell
.\.venv\Scripts\zavix-paper order PAPER-1 buy ZX-UPSTREAM 50 --key first-buy --validity gtc
```

```powershell
.\.venv\Scripts\zavix-paper step PAPER-1 --until 2026-10-30
```

Other commands: `status`, `approve`, `cancel`, `mode`, `kill`, `reset --yes`, `clone`, `reconcile`, `backup`, `restore`. The website's Portfolio page shows the practice books (read-only).

## Real end-of-day prices (Tej HQ)

Real NSE/BSE daily prices (open, high, low, close, volume) and splits/bonuses from Tej HQ's free keyless service, which republishes the exchanges' public daily files. **End of day only** - refreshed about 18:30 IST on trading days - and always labelled END OF DAY, never live. Its terms allow private paper trading and private dashboards; the prices are kept only on this computer (`data\market.db`, `data\market\`) and never uploaded. If Tej HQ is unavailable, stored prices stay in use and show STALE when old.

Fetch prices for chosen NSE symbols, or for your own holdings and watchlist:

```powershell
.\.venv\Scripts\zavix-prices sync --symbols RELIANCE TCS INFY
```

```powershell
.\.venv\Scripts\zavix-prices sync --portfolio-db data\portfolio.db
```

Write the files the other tools read, then use them (charts shown here):

```powershell
.\.venv\Scripts\zavix-prices export --symbols RELIANCE TCS INFY
```

```powershell
.\.venv\Scripts\zavix-technical report data\market\bars_eod.json
```

The same two files work with `zavix-risk report --prices data\market\prices_eod.json`, `zavix-paper --bars data\market\bars_eod.json ...`, `zavix-brief run` and `zavix-web` (`--prices` and `--bars`).

## Trading from the website (virtual money)

Approved in [docs/decisions/0003-website-trading-api.md](docs/decisions/0003-website-trading-api.md). Start the site on your own records (or `--demo` for the sample), then open http://127.0.0.1:8765:

```powershell
.\.venv\Scripts\zavix-web
```

- **Portfolio page:** add a real holding (ISIN, NSE symbol, sector, quantity, buy price, charges, date - preview first, then save), add or remove watched stocks, and fetch end-of-day prices from Tej HQ.
- **Trade page:** create a practice book (empty with ₹10,00,000 virtual cash, or a copy of your real holdings), place virtual orders (market, limit, stop-loss, stop-limit, trailing; checked first and confirmed), approve or cancel them, use the kill switch, reset a practice book, and **process the next trading day** once its end-of-day prices are in - orders fill on those prices like an after-market order.
- Safety: this computer only; every change needs the page's secret token and this site's own origin, so other websites can't change anything; your real-holdings record is never traded; everything is logged and every practice book is reconciled after each change. Start with `--read-only` to turn changes off.

## Testing everything

- Unit and safety tests: `.\.venv\Scripts\python -m pytest`
- End-to-end check of every tool and the website (demo and a temporary real-data copy): `.\.venv\Scripts\python scripts\e2e_check.py --online`
- Step-by-step manual checklist: [TESTING.md](TESTING.md)
- CSV exports: `zavix-paper ... export BOOK` or `export --holdings` (files in `data\exports\`). Evening price update by hand: `scripts\evening_prices.ps1`.

## Synthetic market, prototype screens and Data Lab (`zavix-web --demo`)

The trading terminal now runs on a **synthetic market**: 50 stocks, 25 mutual funds and 18 IPOs whose *names* come from the owner's reference files (labels only) and whose every number - prices, charts, results, NAVs, IPO terms - is generated by `scripts\make_market.py` (reproducible from a seed). Grey-market figures, real ISINs and fund-manager names are deliberately not used. All screens of the prototype are backed by the agents: Stocks & Markets (sparklines, Agent 06 trend/RSI, sector heatmap, Take Action), Market screener with 1D/1W/1M/1Y/5Y charts and agent notes, Mutual Funds with practice lump sum and SIP (Agent 05 look-through; stale factsheets show "unknown"), Action Taken (my trades), IPO practice applications with simulated allotment (Agent 07), Watchlists with price alerts checked on processed days (Agent 06), a Tax & fee simulator (illustrative rates in `config\tax_rates.toml`), and the **Data Lab**: change the news scenario, upload a synthetic file (checked by the agent's own rules), regenerate the market from a seed, and watch all agents re-run step by step.

```powershell
.\.venv\Scripts\zavix-web --demo
```

Regenerate the default dataset after editing the name lists in `fixtures\market\`:

```powershell
.\.venv\Scripts\python scripts\make_market.py
```

What data each agent needs: [docs/SYNTHETIC_DATA_GUIDE.md](docs/SYNTHETIC_DATA_GUIDE.md).
