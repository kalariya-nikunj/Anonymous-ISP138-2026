# Data permission register

Every input the project reads must be listed here with its mode, permitted purpose and fallback before code may use it.
Checked 18 Dec 2026. Re-check before enabling anything marked "off".

| Source ID | Publisher / URL | Format seen | Usage conditions found | Live retrieval | Offline fallback |
|---|---|---|---|---|---|
| `fed_press_all` | Federal Reserve Board — https://www.federalreserve.gov/feeds/press_all.xml | RSS 2.0; title, link, guid, description, category, pubDate (`Wed, 9 Dec 2026 19:00:00 GMT`) | Board website content is public domain and may be copied with citation to the Board ([disclaimer](https://www.federalreserve.gov/disclaimer.htm)). Third-party material excluded. | **On** (owner approved 18 Dec 2026) | Stored data + fixtures in `fixtures/event_intel/` |
| `fed_press_monetary` | Federal Reserve Board — https://www.federalreserve.gov/feeds/press_monetary.xml | same as above | same as above | **On** (owner approved 18 Dec 2026) | Stored data + fixtures |
| `rbi_press` | Reserve Bank of India — https://rbi.org.in/pressreleases_rss.xml | RSS 2.0; title, description (HTML), link, pubDate **without a time zone** (`Fri, 18 Dec 2026 12:40:00`); no guid seen | RBI [website policies](https://www.rbi.org.in/Scripts/Disclaimer.aspx): reproduction allowed accurately with acknowledgement, **but caching, framing and deep links to internal pages need RBI's written permission.** | **Off — blocked.** Needs written RBI permission (or a legal opinion that private, non-displayed use is fine) before enabling. | Fixtures only |
| `rbi_notifications` | Reserve Bank of India — https://rbi.org.in/notifications_rss.xml | assumed same as press feed (not inspected) | same as above | **Off — blocked** | Fixtures only |

## Market prices: Tej HQ end-of-day (enabled 19 Dec 2026, owner approved)

| Item | Detail |
|---|---|
| Source | Tej HQ, https://api.tejhq.dev - keyless endpoints `/v1/ohlcv/{exchange}/{symbol}` and `/v1/actions/{symbol}` only |
| What it is | Independent project republishing NSE/BSE **public bhavcopy** files. "TejHQ holds no licence from NSE, BSE or NSE Indices." |
| Mode | **END OF DAY** - refreshed 18:30 IST on trading days, retry 21:30. Never labelled live. |
| Terms checked | https://tejhq.dev/data-terms (updated 2026-11-26): personal use includes "Paper trading and forward testing" and "Private dashboards ... that only you can access". Showing it to others needs a paid commercial plan. "Publishing or reselling the raw data is not permitted." No SLA on free use. |
| How we comply | Website and data stay on this computer (127.0.0.1). Real prices are stored only in `data/market.db` and `data/market/` (git-ignored, never uploaded to the public repository). Tests use made-up responses. |
| Limits respected | Keyless: 500 calls/day, 5 per 10 seconds - the client waits 2.1 s between calls; one sync uses 2 calls per symbol. |
| Fallback | If Tej HQ fails, stored prices are kept and shown STALE when old; prices can also be given by hand in a MANUAL price file. |
| Not used | Paid tiers, keys, billing endpoints, sign-up. No personal data is sent. |

Rejected after checking: Moneycontrol (blocks automated access, no public API), TrueData free tier (web apps only, "Workspace plans do not include any API access"), Yahoo Finance (terms forbid automated access), Groww/Zerodha live data (paid). Live prices later: the owner's own broker API (e.g. Kotak Neo or 5paisa state free streaming) - needs a new approval.

## Portfolio inputs

| Input | Mode | Purpose | Where | Fallback |
|---|---|---|---|---|
| Sample portfolio `fixtures/portfolio/sample_portfolio.json` | SYNTHETIC | Tests and demos only. Fictional companies; ISINs use the unassigned country code `ZZ` so they cannot match a real security. | Loaded into `data/demo/portfolio_sample.db` | n/a |
| Your real holdings (later) | MANUAL | Private analysis on this computer only | `data/portfolio.db` (git-ignored); never sent to any model or service | Missing data stays "unknown" |
| Prices | none yet | - | - | Market value shown as "unavailable"; nothing is labelled live |

## Official sources checked 18 Dec 2026 (from the media-list follow-up)

Method: read each site's feed list, terms page and robots.txt; for ECB, SEBI and FDA, one download of the feed (generic User-Agent) and a parse test. Quotes are short; re-read the pages before enabling.

| Source | Feed URL | Terms found | robots.txt | Our download + parse | Verdict |
|---|---|---|---|---|---|
| **ECB** press releases, speeches, press conferences | https://www.ecb.europa.eu/rss/press.html | [Disclaimer](https://www.ecb.europa.eu/services/disclaimer/html/index.en.html): free use, ECB must be cited, changes must be stated (read via summary - re-check wording) | RSS allowed; `Crawl-delay: 5` | ✅ RSS 2.0, 15 items, all dates valid (`Fri, 18 Dec 2026 10:00:00 +0100`) | **On** (owner approved 18 Dec 2026) |
| **SEBI** press releases + circulars + orders (one mixed feed) | https://www.sebi.gov.in/sebirss.xml | **Not found** - no copyright/terms link located on the homepage | RSS allowed | ✅ RSS 2.0, 30 items; dates are date-only (`17 Dec, 2026 +0530`) - parser now supports this. Many items are appeals/recovery notices naming individuals. | **Hold** until you find SEBI's website policy (check the site footer in a browser) |
| **US FDA** press releases | https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/press-releases/rss.xml | [Website policies](https://www.fda.gov/about-fda/about-website/website-policies): not copyrighted, may be used freely | Feed path allowed; `Crawl-Delay: 30` | ❌ Our download was redirected to an **"abuse detection" page** (bot protection) | **Off.** Content is free but the site refuses automated clients; do not work around it. Manual reading only. |
| **US EIA** Today in Energy, press releases | https://www.eia.gov/rss/todayinenergy.xml, https://www.eia.gov/rss/press_rss.xml | [Copyright & reuse](https://www.eia.gov/about/copyrights_reuse.php): public domain, acknowledge with publication date | ❌ **`Disallow: /rss`** blocks these feeds | not downloaded (respecting robots.txt) | **Off.** Respect robots.txt. (Fuel-price feeds outside /rss are allowed but not market-relevant for India.) |
| **Bank of Japan** | no RSS page found (feed list URL returned 404) | [Copyright](https://www.boj.or.jp/en/about/copyright.htm): may be copied with credit; commercial use needs permission; no alteration | robots.txt not found (404) | - | **Not possible yet**: no feed located |
| **PIB India** | not verified | not verified | not verified | site returned **403 Forbidden** to automated fetch | **Unknown**: check by hand in a browser |
| **NSE** corporate announcements | not verified | not verified | redirects to nseindia.in | site **timed out** | **Unknown**: NSE is known to block non-browser clients; check terms by hand |
| **BSE** corporate announcements | not verified | not verified | 403 | site returned **403 Forbidden** | **Unknown**: check by hand |
| **OPEC** | not verified | not verified | not verified | site returned **402** to automated fetch | **Unknown**: check by hand |

Rule applied: a site that blocks automated clients (403, bot-protection page, robots.txt disallow) is treated as **not permitted for automated collection**, even if its content is public domain. We never disguise the client or bypass protection.

## Decisions

- RBI pubDate has no time zone. The parser assumes IST (UTC+05:30) for RBI only, and flags each such item `timezone_assumed_ist` so the assumption stays visible.
- Fixture items are synthetic. Their titles start with `[FIXTURE]`, their links use the reserved `fixture.invalid` host (they can never open a real page), and the digest labels the whole report FIXTURE.
- The collector sends a generic User-Agent (`ZavixAI-collector/0.1`) with no personal details.
- Not covered yet (shown as gaps in every digest): ECB, BoJ, PBoC, Government of India (PIB), SEBI, NSE/BSE filings, crude/FX/yields, geopolitical reporting.
