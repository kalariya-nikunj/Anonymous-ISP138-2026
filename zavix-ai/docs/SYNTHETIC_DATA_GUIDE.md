# Synthetic data guide - what to feed each agent

Zavix AI runs on **synthetic data only**. Every agent below has a sample file in `fixtures\` you can copy and edit;
the "edge cases" are what prove each agent works. After changing data, check with
`.\.venv\Scripts\python scripts\e2e_check.py` (all agents) or each agent's `demo` command.

Rules for all synthetic data: fictional company names (mark them "FICTIONAL"), ISINs with the unused country code `ZZ`
and a correct check digit, file `mode` set to `SYNTHETIC` or `FIXTURE`, times as ISO dates with a time zone.

## Agent 01 - Event Intelligence  ·  `fixtures/event_intel/` (RSS XML files + `manifest.json`)
| Provide | Fields | Proves |
|---|---|---|
| News items | title, link, publication date-time, summary, source (Fed / RBI / ECB) | collection |
| Same item twice | identical item in two batches | de-duplication |
| Corrected item | same link, new text, later time | corrections kept as version 2 |
| Old version re-sent | earlier text again | a correction is never undone |
| Broken item | missing link or title | bad data rejected |
| Bad / future date | unreadable date, or later than collection time | no future information |
| Date-only item | date without a time | "time unknown" handled |
| Source down | a manifest batch marked unavailable | gaps shown, not hidden |

## Agent 01 (media) - synthetic news desk  ·  `fixtures/market/news.json` (made by `scripts/make_market.py`)
| Provide | Fields | Proves |
|---|---|---|
| Headlines that describe generated data | id, headline (starts "[SYNTHETIC]"), summary, category, sentiment, publishedAt, source, related symbols, `values` = the true numbers described | media reports are qualified, never plain fact |
| A misprint | `deliberate_error: true`, a headline number that differs from `values` | the reviewer holds back wrong numbers |
| A future story | publishedAt after the report time | not used yet |

## Agent 02 - India Impact  ·  `fixtures/india_impact/*.json`
| Provide | Fields | Proves |
|---|---|---|
| Big price move | driver `crude_oil` or `usd_inr`, previous value, current value, period, evidence id | sector tailwinds / headwinds |
| Small move | change under the threshold (crude < 5%) | "below threshold" |
| Rate decision | driver `us_policy_rate` / `rbi_policy_rate`, decision hold/hike/cut, surprise, consensus source | policy effects |
| Rumour | `source_type: media` | held back as unconfirmed |
| Revised signal | same id, version 2, new values | newest version wins |
| Quiet day | checked drivers, no signals | "nothing changed" ≠ "no data" |
| Unknown driver | a driver not in the rule map | refused safely |

## Agent 03 - Portfolio & Risk  ·  `fixtures/portfolio/sample_portfolio.json`, `sample_prices.json`
| Provide | Fields | Proves |
|---|---|---|
| Instruments | id, ISIN, name, type (equity/etf/mutual_fund), sector or null, NSE/BSE symbol with dates | identification, symbol changes |
| Holdings (lots) | quantity, cost in paise, fees, purchase date, basis complete yes/no | value and profit/loss |
| Watchlist | instruments with no quantity | zero weight in totals |
| Prices | instrument, price, date | valuation |
| Edge cases | 8-day-old price, missing price, future-dated price, unknown sector, imported average cost, one stock > 20% of the book | stale/unknown handling, risk warnings |
| Risk profiles | `config/risk_profiles.toml` limits | profile warnings |

## Agent 04 - Evidence Reviewer  ·  `fixtures/evidence_review/adversarial_bundle.json`
| Provide | Fields | Proves |
|---|---|---|
| Evidence | id, source kind (official/market_data/media), seen time, published time, numbers, story group (`root`), replaced-by | what claims are checked against |
| Claims | id, kind (fact / inferred_effect / prediction), text, evidence ids, time, subject + direction | what gets judged |
| One trap per rule | correct claim; fake evidence id; evidence seen after the claim; future-dated filing; "80% probability"; wrong maths (15% vs 12%); no citation; outdated version; media only; two outlets copying one story; forecast; "because another agent said so"; two contradicting claims | release / qualify / withhold / reject |

## Agent 05 - Company & Fund  ·  `fixtures/company_fund/fundamentals.json`
| Provide | Fields | Proves |
|---|---|---|
| Quarterly results | company, quarter end, filed time, revenue, EBITDA, net profit, EPS (4+ quarters for P/E) | growth, margins, P/E |
| Restated quarter | same quarter filed again later | corrections |
| Future filing | filed after the report time | invisible |
| Loss then profit | negative then positive profit | swing flag |
| Peers | 2+ companies in one sector | peer comparison |
| Shareholding × 2 quarters | promoter, pledged, FII, DII, public % (sum 100) | promoter / pledge flags |
| Fund factsheets | fund, portfolio date, publish date, holdings (ISIN, sector, weight), cash %, mandate limits | look-through |
| Edge cases | factsheet > 45 days old, holdings not adding to 100%, holding over the mandate limit | "exposure unknown", partial, mandate warnings |

## Agent 06 - Technical  ·  `fixtures/technical/bars.json` (made by `scripts/make_technical_fixture.py`)
| Provide | Fields | Proves |
|---|---|---|
| ~1 year of daily bars per stock | date, open, high, low, close, volume, complete yes/no, received time | trend, RSI, ATR, 52-week range |
| Corporate actions | split/bonus, ex-date, shares before/after | split-adjusted prices |
| Edge cases | today's unfinished bar; impossible bar (high < close); corrected bar; recorded split (−80%); crash with no record (−78%); exact −50% with no record; close at the circuit band; 3× volume | split vs collapse, circuit, unusual volume |

## Agent 07 - IPO  ·  `fixtures/ipo/ipos.json`
| Provide | Fields | Proves |
|---|---|---|
| Offer documents | issue, version, type, filed time, price band, lot, open/close/listing dates, fresh issue + OFS (₹ cr), uses of money, post-issue shares, profit, revenue, peer P/Es, reservation %, risk factors | valuation, status, flags |
| Correction | version 2 with new band/lot | new terms replace old |
| Subscription | time, times subscribed per category | latest figures |
| Grey-market quotes | premium ₹, rumour source | never used |
| Edge cases | SME issue, loss-making, uses not adding up, 90% OFS, promoters < 51%, future-dated document | warnings |

## Agent 08 - Assistant  ·  questions + `config/assistant_phrases.toml`
| Provide | Proves |
|---|---|
| Questions in English, Hindi, Hinglish, Gujarati for: summary, what changed, portfolio, impact, risk, uncertain, companies, charts, IPOs | right topic, right language |
| Order requests in all four languages ("buy", "खरीदो", "kharido", "ખરીદો", "apply") | always refused |
| Nonsense question | help message |
| Same summary in four languages | identical amounts, dates, sources |

## Paper-trading simulator (with approval)  ·  uses Agent 06 bars
| Provide | Proves |
|---|---|
| Virtual cash, market/limit/stop/trailing orders, buy/sell, quantities | each order type |
| Edge cases: same request twice, sell more than owned, order over the size limit, stop gapped through, lower-circuit lock, split on a holding, kill switch, reset | safety rules |


## Extras (indices, ETFs, calendar, starter account)

| File | What | How it is made |
|---|---|---|
| `indices.json` | Synthetic indices, breadth, heatmap, institutional flows | Computed from the 50 generated stocks; flows generated and loosely tied to the day's index move. No real index, FX or commodity values. |
| `etfs.json` | 8 ETFs | Names as labels; index trackers follow their generated index (tracking error computed); gold/silver/international generated; liquid ETF held at 1000. |
| `calendar.json` | Future results and dividend dates | Generated; dividend amount = half the generated yearly yield. |
| `starter.json` + `starter_layout.json` | SIPs, alerts, IPO application, holdings, watchlist | Layout from the owner's demo-account file; prices from the synthetic market. |
