# Media source register (from the owner's reference lists)

Inputs: "Top 35 Global Media Outlets Moving Indian Markets" and "Top 5 Indian Financial Media Outlets Moving Domestic Stocks" (owner-supplied PDFs, 18 Dec 2026). The PDFs' descriptions of each outlet's market impact are the authors' claims, not verified facts.

## Rules

1. **Media reports are leads, not facts.** A media item is shown as `MEDIA REPORT - unconfirmed` until an official source confirms it (an Agent 04 job). This follows the PDF's own verification rule: check the official NSE/BSE announcement before acting on a "sources say" headline.
2. **Opinions are not evidence.** Stock calls, brokerage targets, technical "breakout" alerts and OI commentary are stored as opinion and can never trigger a paper trade or a recommendation.
3. **No outlet is enabled until its terms are checked and the owner approves.** Paywalled content is never scraped. Only headline + link + time from a publisher's own RSS feed, if its terms allow personal use.
4. **Corroboration counts outlets, not copies.** Many outlets re-report one wire story (Reuters, AP, PTI). Five copies of one wire report are one source.

Status key: **Not checked** = terms not yet read · **Paywall** = subscription content, manual reading only.

## Indian outlets (domestic stocks)

| Outlet | Topics that move stocks (per PDF) | Confirm with (official) | Used by | Status |
|---|---|---|---|---|
| CNBC-TV18 / CNBC Awaaz | Block deals, management interviews, broker targets, RBI/SEBI reactions | NSE/BSE announcements and bulk/block deal files, RBI, SEBI | 01, 05 | Not checked (TV: no feed) |
| Moneycontrol | Results, USFDA outcomes, order wins, promoter stake sales | NSE/BSE filings, USFDA databases | 01, 05 | Not checked |
| ET Now / The Economic Times | Ministry decisions (defence, railways, PLI), M&A scoops, MF shifts | PIB / ministry releases, NSE/BSE filings, AMFI portfolio disclosures | 01, 02, 05 | Not checked |
| Zee Business | Intraday calls, breakouts, OI analysis | Exchange data only; calls are opinion | (opinion only) | Not checked |
| NDTV Profit / LiveMint | Governance investigations, regulatory scrutiny, bank liquidity | SEBI orders, RBI data, company filings | 01, 04, 05 | Not checked |

## Global outlets, grouped by the driver they cover

| Driver (for Agent 02) | Outlets in the PDF | Official / primary confirmation |
|---|---|---|
| Central banks and rates | Bloomberg, Reuters, WSJ, FT, Nikkei Asia, NHK World, Yicai | Fed (enabled), RBI (fixtures), BoJ, ECB, PBoC releases |
| US markets, yields, dollar | CNBC (US), MarketWatch, Barron's, Yahoo Finance | US Treasury data, exchange data (licence needed) |
| US earnings → Indian IT/EMS | Yahoo Finance, Barron's, Taipei Times / Focus Taiwan, Korea Herald | Company filings (SEC EDGAR, TWSE) |
| China economy, metals | Caixin Global, SCMP, Xinhua, Yicai | NBS China data, official PMI releases |
| Japan, yen, supply chains | Nikkei Asia, Japan Times, NHK World, Kyodo | BoJ, Japan MoF releases |
| Europe demand, autos, aerospace | FT, Handelsblatt, Les Échos, BBC Business, Economist | Eurostat, ECB, company filings |
| Crude oil, OPEC+, shipping | Reuters, Al Jazeera, Arab News, OilPrice.com, TASS / Moscow Times | OPEC releases, US EIA data, PPAC (India) |
| Gold and metals | Kitco News, Australian Financial Review | LBMA, World Gold Council, exchange data |
| Pharma regulation | Politico, FiercePharma / STAT News | USFDA warning letters, inspection records, approvals |
| Geopolitics, elections | AP, Reuters, BBC, Al Jazeera, Economist | Government statements (lead only, often no single official source) |
| ASEAN, GIFT Nifty sentiment | Straits Times, Business Times | NSE IX / exchange data (licence needed) |
| Economic calendars | Investing.com, Trading Economics | The statistical agency that published the number (BLS, MoSPI, etc.) |

## What this changes in the plan

- **Agent 01:** sources now carry a kind: `official`, `media` or `aggregator`. Media and aggregator items are labelled unconfirmed in the digest. **No media source is enabled.**
- **Agent 01, next sources to evaluate (official, free, matching the PDF's drivers):** BoJ, ECB, PIB India, SEBI, NSE/BSE corporate announcements, USFDA, OPEC, US EIA. Each needs a terms check before enabling.
- **Agent 02:** the driver groups above seed its "event → Indian sector" map (e.g. crude → OMCs, paints, aviation; China PMI → metals; USFDA → pharma), with the PDF claims treated as hypotheses to test.
- **Agent 04:** implements rule 1 (media → official confirmation) and rule 4 (wire-copy counting).
- **Media candidates to check first** (likely to publish public RSS; terms unknown): The Economic Times, Moneycontrol, LiveMint, NDTV Profit, BBC Business, Al Jazeera, CNBC (US), MarketWatch.
