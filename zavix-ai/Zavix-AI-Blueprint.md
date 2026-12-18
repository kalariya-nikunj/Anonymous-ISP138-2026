# Zavix AI | Product and engineering blueprint

17 December 2026 · Private research and practice first · ₹0 incremental service spend · Design only

## Decision

Build four independent research roles for the first useful briefing, then add three specialists and one conversational interface. Eight is a design choice. A single model can perform all eight jobs sequentially. A scheduled Python workflow handles coordination, retries, budgets and approvals. Each role must earn its place against a simpler baseline.

The core question at 8:30 am IST is **what changed overnight, which of my holdings or watched instruments could be affected, and what evidence would change that assessment over three to six months?** Intraday practice can use short candles when available. It does not turn a medium-term assessment into a minute-by-minute forecast. No automatic entry, stop and target recommendations.

## What the supplied designs already do

The source is TradeSphere_Final (1).html. Its title and header use Zavix AI. This is a static review of the HTML, styles and browser logic. No interactive browser test was performed.

| Area | Present in the prototype | Proposed change |
|---|---|---|
| Shell | Glass panels, search, fullscreen, scrolling quotes with pause, greeting, privacy control, holdings selector, KPI cards, market sidebar, responsive breakpoints | Preserve the visual hierarchy. Replace the fixed name with a local profile. Show source, market time and age on every quote. Pausing animation must never stop monitoring. |
| Dashboard and Market | Stock filters, winners and losers, sectors, heatmap, what-if quantities, sample indices and currencies | Put overnight changes above the stock table. Keep global indicators as context. Replace the F&O-labelled equity heatmap with an equity sector view. |
| Charts | spark() chooses between two SVG paths by sign | Use timestamped OHLCV bars, volume, interval, indicator overlays, support/resistance, trendlines and evidence-linked annotations. Hide unavailable depth. Show adjusted and raw history distinctly. |
| Watchlist | Multiple named lists, add/remove, search, price triggers | Match ISIN and venue, show trigger history and data gaps. Merge duplicate news across lists. |
| Portfolio | Manual symbols and actual quantities with average cost, local storage and paper positions | Capture date, cost, fees and quantity per purchase lot, sales and corporate actions. Import old averages as incomplete. Manual records stay local. Clone into an isolated experiment. |
| Actions | Buy, sell existing, short, limit reserves, stops, targets, close/modify, history and CSV | Replace browser fills with a persistent simulator. Reserve sell units as well as cash. Restrict short simulations to supported sessions. |
| IPO and funds | Sample open/upcoming/closed issues, reservations, random allotment, fund filters, SIP calculator, manually run instalments | Use verified issue documents, dates and status. Keep simulated applications separate. Track actual published NAV dates, scheduled instalments and ETF market prices separately. |
| News and tax | Sample stories, flat adjustable tax and fee assumptions | Show linked evidence, conflicting accounts, tax-year inputs and missing records. Never present the current estimate as a filing. |

**Critical defects before reuse.** tick() and tickQuotes() generate random movements every three seconds. The timer skips ticks during modal or form use. Stops can therefore pause while someone enters an order. resetDemo() clears manual holdings too. IPO allotment is random. A single browser storage key holds multiple kinds of sensitive state. Preserve an export before migration and make reset apply only to a selected practice book.

Sketch 1 becomes a first-run manual lot form, an index strip and a holding detail drawer. The drawer compares selling now with holding six months under downside, base and upside assumptions. Show estimated net proceeds, fees, tax change, uncertainty, chart and linked news. Keep the IPO status tabs and application button, clearly marked as practice. Sketch 2 adds human override, circuit and stop alerts, filtered notifications, risk profiles, 52-week ranges and a tested pattern library. On phones prioritise the brief, holdings and alerts. Collapse the sidebar and use expandable rows instead of forcing a wide table.

## Agent contracts and build order

Each role accepts an as-of time, a task, permitted evidence IDs and a versioned input. Each returns a short summary, supporting IDs, missing information, contradictions, validity period and status. Facts, inferred effects and measured predictions are separate fields. A missing source or model must produce a visible limitation. Test each role from saved examples before linking it to another role.

| Order | Role | Work and output | First acceptance test |
|---|---|---|---|
| 1 | Event analyst | Deduplicate releases and reporting. Extract what changed, previous value, publication time and affected drivers. Flag rumours and revisions. | Five reposts of one Fed statement yield one event. A correction supersedes it. |
| 2 | India impact analyst | Trace a driver through rates, FX, demand or input costs to Indian sectors. Include competing explanations and evidence against the thesis. | A crude surge distinguishes producers, processors and consumers. Do not assume every oil company benefits. |
| 3 | Portfolio and risk analyst | Join exposures to holdings and watchlists locally. Explain concentration, risk profile, allocation scenarios and sell/hold comparisons using computed results. | A watched stock has no weight in portfolio P&L. Unknown exposure stays unknown. |
| 4 | Evidence reviewer | Independently check sources, timing, unsupported numbers and contradictions. Release, qualify or withhold each claim. | Reject a fabricated citation, a future filing and an unsupported confidence percentage. |
| 5 | Company and fund analyst | Read financial statements, results, peer metrics, institutional disclosures, fund holdings and mandates. Identify material changes, valuation assumptions and overlap. | A stale fund factsheet cannot establish current exposure. |
| 6 | Technical analyst | Explain computed trend, volatility, volumes, patterns and levels across intervals. Compare with the fundamental thesis. | Ignore incomplete bars and distinguish a split from a collapse. |
| 7 | IPO analyst | Compare mainboard and SME offer documents, valuation, proceeds, risks, subscription snapshots and listing scenarios. | A corrected offer document replaces old terms. Unverified grey market quotes never drive an action. |
| 8 | Multilingual assistant | Answer questions in English, Hindi, Hinglish and Gujarati using reviewed reports and read-only tools. Provide concise and detailed views. | All four versions preserve amounts, dates, caveats and citations. No order permission. |

Route only relevant events through costly analysis. Re-run the reviewer on material new conclusions. A second model is optional for disputed claims. Agreement between agents is not evidence of accuracy.

### Example briefing test fixture

Suppose a central bank keeps rates unchanged overnight. Record the release time and original statement. If there is no timestamped consensus forecast, mark the surprise unknown. Check whether bond yields and currency data are available before claiming a market reaction. Match rate-sensitive holdings, explain funding-cost and demand channels, and identify upcoming results that could confirm or offset them. A user with no matching holdings sees a short watchlist note or no alert. No trades follow from the headline.

## Architecture

```mermaid
flowchart TD
  P[Permitted public releases and files] --> I[Collect, timestamp, validate, deduplicate]
  I --> E[(Evidence and instrument history)]
  E --> A[1 Events and 2 India impact]
  E --> B[5 Companies and funds, 6 Charts, 7 IPOs]
  M[Manual lots and watchlists] --> L[(Private local database)]
  L --> C[Local exposure, risk and tax calculations]
  A --> D[3 Portfolio interpretation]
  B --> D
  C --> D
  D --> V[4 Evidence review]
  V --> R[Reports, notifications and 8 Chat]
  R --> U[Dashboard and approval inbox]
  E --> F[Data permission and freshness checks]
  U --> G[Manual, approval or automatic practice rules]
  F --> S[Paper execution and risk controls]
  G --> S
  S --> T[(Virtual orders, fills and ledger)]
  T --> C
  V --> H[Forecast register and later evaluation]
```

The scheduler runs the graph. The private database never feeds a public model directly. Cloud processing, if enabled, receives only permitted public text. Local templates combine public analysis with private amounts. Treat retrieved documents as untrusted content. Restrict tools to read-only access and allowlisted sources. No model has a broker, payment or ledger write tool.

### Backend and storage

Start with Python, Pydantic for validated records, SQLite for local transactions, pandas or Polars for history, TA-Lib for indicators and pytest for repeatable tests. Use a command-line runner and Windows Task Scheduler before adding FastAPI. Later use React, TypeScript and Vite with the existing CSS and a chart library such as Lightweight Charts after checking licence and attribution. Add PostgreSQL and account isolation only when needed.

| Tables | Important fields and integrity rules |
|---|---|
| instruments, listings, sessions, corporate_actions | ISIN, exchange, symbol history, scheme code, trading calendar, price band, effective date and adjustment factor |
| sources, documents, events, event_links | URL, permission, published time, first observed time, version, hash, entity, superseded ID. Store permitted excerpts only. |
| quotes, bars, nav_history | Listing, source, event and receipt times, mode, currency, interval, OHLCV, completeness. Unique by source, instrument and time interval. |
| books, lots, watchlists, risk_profiles | Owner, manual/paper/clone, parent snapshot, quantity, cost, acquisition date, strategy and limits |
| orders, reservations, fills, journal | Book, unique request key, side, type, trigger, status, fill quantity, price, fees and balanced postings. Store cash in paise and fractional units as fixed decimals. |
| issues, applications, fund_plans | Document version, lot size, price band, status, blocked practice cash, NAV date, instalment schedule |
| agent_runs, claims, evidence_links, forecasts, outcomes | As-of cutoff, model and prompt version, evidence IDs, benchmark, horizon, expiry and realised outcome |
| alerts, deliveries, approvals, tax_rules, tax_runs | Duplicate suppression key, delivery receipt, reviewer, expiry, jurisdiction, effective dates and inputs |

Use UTC storage and IST display. Back up locally with encryption and test restore. Keep credentials outside source control. Record corrections as new entries. Bind the first API to localhost. Suggested reads are /briefs, /evidence, /books, /charts and /forecasts. Separate writes for /manual/lots, /paper/clones, /paper/orders and /paper/approvals. Reject any paper order targeting a manual book. Stream validated updates to the dashboard through server-sent events. Reconnect using a snapshot and sequence number.

## ₹0 feasibility and operating plan

The inspected laptop runs Windows 11 Home Single Language (10.0.26300), Intel i5-1135G7, 8 GB installed RAM and integrated Iris Xe. Windows reported about 0.8 GB available memory at inspection and roughly 12.5 GB free on C and 148 GB on D. Store bounded history on D. Avoid running several local models. Benchmark a small quantised model only after freeing RAM. No inference benchmark has been run. Existing internet, electricity and hardware are assumed.

| Need | First implementation | Boundary or fallback |
|---|---|---|
| Global monitoring | Start with [Fed releases](https://www.federalreserve.gov/feeds/feeds.htm) and [RBI feeds](https://rbi.org.in/Scripts/rss.aspx). Add issuer filings, government releases, budgets, global indices, FX, energy, geopolitical reporting, FII/DII series and sentiment as rights and coverage permit. | Track source health and missing regions. Social posts are leads only. Store the original time and any revisions. Public visibility alone does not grant reuse rights. |
| Indian prices | Begin with hand-entered observations or authorised historical files such as permitted [NSE reports](https://www.nseindia.com/all-reports). Run a historical session on a replay clock. | No verified free broker-independent one-second feed for this use. [NSE](https://www.nseindia.com/static/market-data/real-time-data-subscription) and [BSE](https://www.bseindia.com/downloads1/Information_Products_Pricing_Sheet.pdf) offer commercial data products. A future feed needs permission for the specific display and simulation use. |
| Funds and IPOs | Use [AMFI published NAVs](https://www.amfiindia.com/net-asset-value/nav-download) where allowed. Use prospectuses, issuer updates and exchange notices. | NAV is dated. ETF quotes follow the exchange feed. Leave unsupported subscription, depth or GMP fields unavailable. Direct real IPO submission conflicts with the disconnected, virtual-only scope. Offer a separately labelled external [ASBA/UPI guide](https://investor.sebi.gov.in/ipo_through_asba.html). |
| Language model | Optional [Gemini free tier](https://ai.google.dev/gemini-api/docs/pricing) for public material if eligible. Cache by document hash, limit requests, use no paid billing or automatic upgrade. | Free-tier data may be used to improve products. Keep personal chat, holdings and tax records local. At quota exhaustion use source headlines, computed figures and local language templates. Mark missing interpretation. |
| Overnight collection | Optional [Cloudflare Workers Free](https://developers.cloudflare.com/workers/platform/limits/) scheduled lightweight checks for public feed changes with bounded storage. Test actual quotas before relying on it. | Offload no heavy analysis to the worker. A sleeping laptop cannot compute private alerts. Catch up from the last successful timestamp and flag gaps. No guaranteed continuous uptime. |
| Alerts | Local inbox first. Opt-in browser push, Telegram and email only after checking available quotas. Send generic alerts with local detail links. | Keep WhatsApp disabled unless the intended delivery is free and permitted. Never send a private portfolio through a public notification. |

**Release boundary.** [SEBI's advisory](https://www.sebi.gov.in/sebi_data/attachdocs/may-2025/1746683724445.pdf) flags unauthorised public virtual trading using listed securities prices. Its [8 May 2026 circular](https://www.sebi.gov.in/sebi_data/attachdocs/may-2026/1778242522289.pdf) sets a 30-day lag for covered educational sharing and usage from 1 July 2026, with agreement requirements for covered sharing and a narrow NISM exception. This is neither a universal private-use delay nor permission to publish a simulator or personalised recommendations. Before any public pilot, obtain an Indian securities-law review of product features, advice/research obligations and market-data licences. Use fictional instruments for public demonstrations pending clearance. No real orders, bank links, deposits, payments or broker credentials in this design.

### Scheduling and human control

Use exchange calendars in Asia/Kolkata. At 07:00 summarise overnight events. At 08:30 rank portfolio implications. At 09:15 check opening feed status and wait for actual observations. During trading, send material changes only. At 15:30 mark closing data preliminary until reconciled. At 18:00 report performance and at 22:00 prepare the global outlook. On holidays publish relevant news and the next scheduled session. Suppress repeated notices unless severity or evidence changes.

* Display LIVE, DELAYED, END OF DAY, REPLAY, MANUAL, SYNTHETIC or STALE with timestamps. One-second rendering is a UI target only. Never invent intervening ticks. Daily files support daily studies only.
* Keep manual records, independent practice capital and dated clones separate. A clone copies lots once at their original basis and starts performance measurement at the snapshot valuation. No double counting. Virtual deposits, withdrawals and resets apply only to the selected simulation.
* Default to manual. Approval mode shows proposed practice order, evidence, capital impact and expiry. Automatic mode requires explicit activation per paper book, a tested rule, size and loss limits, a kill switch and valid session data. Recheck limits at fill. Block duplicate, stale, out-of-session and unsupported orders. Never let prose trigger a trade.
* Model market, limit, stop and trailing orders. Triggering is distinct from filling. Check tick size, holidays, available quantity, depth, volume participation, circuits, gaps, fees, slippage and partial fills. If a stop is crossed without a buyer, leave it unfilled. Where only bars exist, label modelled fills and test pessimistic assumptions. Never claim an exact queue position.
* Calculate 52-week ranges, exposure, drawdown and unusual volume in code. Mark incomplete history. Define risk caps by strategy. Describe anomalies without alleging manipulation. Start with [TA-Lib](https://ta-lib.org/api/candlestick-outputs/), then document and test additional distinct patterns towards 100+. Track definition, lookback, positive and negative examples, frequency and incremental usefulness. Avoid counting aliases or assuming profitability.
* Tax estimates require dated lots, sales, charges, classification, dividends, relevant outside income and losses. Version rules by period and validate against [Income Tax Department guidance](https://www.incometax.gov.in/iec/foportal/help/individual-business-profession). Handle short/long-term gains, fees, dividends and loss scenarios separately. Reserve intraday and F&O reporting for manual records and verified rules. No F&O trading in scope. Show incomplete estimates when inputs are absent. Export annual PDF and XLSX with assumptions. Exclude simulated gains from actual records.

## Repository review and testing plan

The [course repository](https://github.com/ArunGupta1987/isp-2026-student) is a teaching resource. The README lists four sessions covering agents, coding costs, ML and specification-driven work. The [outline](https://github.com/ArunGupta1987/isp-2026-student/blob/main/Course%20Outline.md) describes a broader curriculum. Borrow its written acceptance tests, Pydantic validation, evidence retrieval, human review, evaluation, security and audit practices. The [token script](https://github.com/ArunGupta1987/isp-2026-student/blob/main/Session%204/thread_tokens.py) measures Claude Code usage. Adapt the budgeting idea with per-run counters. The course assumes provided Claude Pro access. Exclude that dependency. Defer FastMCP, hosted tracing, vector search and Supabase until concrete integration, search or multi-user needs justify them. Review covered the index, outline and script, not every slide deck.

| Milestone | Deliverable | Gate before moving on |
|---|---|---|
| 0 | Data permission register, instrument IDs, sample lots, event schema and replay clock | Every input has a mode, timestamp, permitted purpose and offline fixture. |
| 1 | Standalone event analyst, then impact, portfolio and reviewer modules | Reproduce a Fed decision, crude shock, false rumour, revision and quiet day from saved inputs. No invented holdings or unsupported claims. |
| 2 | Company/fund, technical, IPO and multilingual roles independently | Pass document version, pattern, translation and missing-data tests. Record latency and quota usage. |
| 3 | Integrated command-line morning report and forecast evaluation | Compare against simple rules on unseen periods. Withhold unsupported probability estimates. |
| 4 | Ledger, paper simulator, tax scenarios and report exports | Reconcile every balance, test duplicate requests, gap stops, simultaneous sells, blocked funds, clone isolation, resets and restored backups. |
| 5 | Connect validated modules to the preserved interface | Verify desktop and mobile flows, privacy, stale labels and continued processing while dialogs are open. |
| 6 | Private shadow trial and later launch review | Log missed alerts, user overrides and actual outcomes. Keep unapproved feeds and commercial features disabled. |

**Forecast evaluation.** Freeze each thesis at its first observable timestamp. Save eligible universe, benchmark, 3- and 6-month target dates, expected direction or range, evidence and invalidation conditions. Use time-ordered rolling tests with overlapping outcome windows excluded between training and evaluation. Include delisted instruments where possible and disclose survivorship gaps. Use only filings available at the time. Test rising, falling and sideways markets. Compare with buy-and-hold, a relevant index and a simple trend rule after costs. Report sample size, coverage, abstentions, false alerts, direction accuracy, excess return, drawdown and calibration for probabilities. Score both horizons independently. Track news latency and missed material events separately. Keep experiments versioned. Require human review and a fresh holdout before changing production rules.

**First useful result.** A local report answering what changed, why it matters to the selected holdings, what is uncertain and where to verify it. Measure whether it finds relevant information faster than reading the original feeds. This can succeed even if predictive accuracy never beats a baseline.
