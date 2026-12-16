# Source and infrastructure facts (researched 2026-12-15)

Gathered by a research sub-agent. LIVE / STALE / BLOCKED = HTTP test that day with an honest User-Agent, checking the newest item date. "Unverified" means the claim came from a third party, or the site blocked automated reading, so the primary terms page was not read. Check these again before relying on them.

## News sources

| Source | Free official feed/API (status) | Terms / blockers |
|---|---|---|
| Reuters | None. RSS discontinued June 2020; outbound feeds return 401 | Licensed (paid) only. Current terms unverified |
| Bloomberg | RSS LIVE: feeds.bloomberg.com/markets/news.rss | ToS bans bots/scrapers without written consent; noncommercial only; no caching or framing; plain links OK |
| CNBC (Versant) | RSS LIVE: cnbc.com/id/100003114/device/rss/rss.html | Personal, non-commercial use only; prohibited-actions page not read |
| Financial Times | RSS LIVE: ft.com/rss/home | Terms unverified (archived: RSS for personal use, commercial reuse needs licence); paywalled |
| WSJ / Dow Jones | Old feeds.a.dj.com STALE (since 27 Jan 2025); new feeds LIVE: feeds.content.dowjones.io/public/rss/RSSMarketsMain, RSSWorldNews, mw_topstories | Third-party (unverified): no commercial products or apps "incl. AI" without permission; paywalled |
| Associated Press | No working RSS (403); AP Media API needs a licensed key | Effectively paid |
| Moneycontrol | RSS returns 200 but STALE (frozen since 23 Apr 2024) | Effectively dead; terms unverified |
| Economic Times | RSS LIVE: economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms | Terms unverified |
| Business Standard | RSS LIVE: business-standard.com/rss/markets-106.rss | Terms unverified |
| Livemint (HT) | RSS LIVE: livemint.com/rss/markets | Third-party: personal non-commercial; no automated scraping (unverified) |
| Hindu BusinessLine | RSS LIVE: thehindubusinessline.com/markets/feeder/default.rss | Terms unverified |
| Federal Reserve | RSS LIVE: federalreserve.gov/feeds/ (press_all, press_monetary, speeches, testimony) | US gov works generally public domain (unverified) |
| RBI | RSS LIVE: rbi.org.in/pressreleases_rss.xml, notifications, speeches, publications | "All Rights Reserved"; no RSS-specific terms found |
| SEBI | RSS LIVE: sebi.gov.in/sebirss.xml | Terms not checked |
| NSE | Official RSS LIVE: nsearchives.nseindia.com/content/RSS/Online_announcements.xml (corporate announcements) | ToU forbids systematic/automated collection, which contradicts its own RSS. JSON API unofficial and needs cookies |
| BSE | Free RSS only for exchange notices (bseindia.com/data/xml/notices.xml) | Corporate announcements are a paid product; api.bseindia.com returns 403 |
| SEC EDGAR | Free; Atom feeds + data.sec.gov JSON | Must declare a User-Agent with contact email; <=10 req/s; 403 without one |
| OPEC | No official RSS found (403); HTML press releases only | Would need page fetching |
| EIA | RSS LIVE (todayinenergy); API v2 free with a registration key | Rate limits not stated |
| PIB India | RSS LIVE: pib.gov.in/RssMain.aspx?... | Copyright policy allows free reproduction (except third-party material) |
| ECB | RSS LIVE: ecb.europa.eu/rss/press.html (+ statpress, pub, blog, fxref-inr) | Free reuse with accurate citation |
| IMF | Press RSS 403/404; publications RSS unverified | No confirmed press feed |
| World Bank | No RSS; JSON search API LIVE (search.worldbank.org/api/v2/news) | Terms not checked |

## GDELT
- Free for academic, commercial and government use; must cite GDELT and link to it.
- DOC 2.0 API: no key; last 3 months only; <=250 records per call; returns URL, title, country, language, date and image. **No article text.**
- DOC API limited to 1 request per 5 s (HTTP 429). The first test call got 429. A third party reports 85–100% of requests refused in Aug 2026. **Unreliable.**
- Events 2.0 / GKG 2.0 raw CSV files every 15 min (data.gdeltproject.org/gdeltv2/lastupdate.txt). Reliable, metadata only. BigQuery costs money beyond the free quota.

## Gemini API free tier
- Free models include Flash and Flash-Lite variants (3.8 Flash, 3.6 Flash, 3.5/3.1 Flash-Lite, 2.5 Flash-Lite, Gemini 4 Hydrogen). Pro and larger Gemini 4 models are paid.
- Per-model limits are no longer published; they appear per project in AI Studio, are not guaranteed, and reset at midnight Pacific. Third-party figures conflict (about 5–15 RPM, 20–1,000 RPD).
- Available in India. Free-tier prompts and outputs may be used to improve Google products and read by human reviewers. Users must be 18+. Apps for EEA, UK or Swiss users must use paid services.

## Hosting
- **Vercel Hobby:** cron at most once per day (±59 min); functions max 300 s; personal or non-commercial use only; 1M invocations, 4 active-CPU hours and 100 GB transfer per month; going over can pause the account.
- **GitHub Actions:** schedule interval >=5 min, best effort (delays of 5–30 min are common, hours occasionally; dropped runs fail silently). Public repos: free runners, but schedules switch off after 60 days without repo activity. Private repos: $12/month credit (~2,000 Linux minutes).
- **Supabase Free:** 500 MB DB, 2 projects, **pauses after 7 idle days**.
- **Neon Free:** 1 GB per project, scales to zero (cold start of a few hundred ms), no pausing like Supabase's.
- **Turso Free:** 5 GB, 500M rows read and 10M rows written per month, no inactivity policy stated.
- **MongoDB Atlas Free:** 0.5 GB, paused after 30 days with no connections.
- **Oracle Always Free:** A1 cut to 2 OCPU / 12 GB in June 2026; idle instances can be reclaimed; Mumbai and Hyderabad capacity reportedly unreliable.

## Key blockers for a ₹0, terms-compliant design
1. Check item dates, not just HTTP status: Moneycontrol and old WSJ feeds are dead but return 200.
2. Reuters and AP have no free feed. OPEC, IMF and World Bank have no confirmed press RSS.
3. Most major media restrict RSS to personal or non-commercial use, and several ban bots or apps. Showing their content in a third-party app is not clearly permitted without written permission.
4. NSE's terms forbid automated collection despite its RSS. BSE corporate announcements are paid.
5. The GDELT DOC API is unreliable; the raw 15-minute files are the dependable route. Neither provides article text.
6. Vercel Hobby cron cannot drive 24/7 collection.
7. GitHub Actions schedules are best effort and switch off after 60 idle days in public repos.
8. Supabase pauses after 7 idle days.
9. Gemini free-tier data is used for training; quotas are unpublished; users must be 18+.
10. Oracle free tier was halved and Indian-region capacity is unreliable.
