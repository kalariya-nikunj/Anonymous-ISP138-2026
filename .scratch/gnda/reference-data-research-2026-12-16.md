# Entity reference data sources (researched 2026-12-15/16)

Gathered by a research sub-agent without a browser User-Agent. [V] = read on the primary page. [S] = from search results or secondary copies. [BLOCKED] = the site refused automated fetching. Check again before relying on any of this.

| # | Source | Data | Licence / terms | Blockers |
|---|---|---|---|---|
| 1 | NSE EQUITY_L.csv [BLOCKED] | SYMBOL, NAME, SERIES, LISTING DATE, ISIN, FACE VALUE… (all NSE equities) [S] | ToU reportedly bans systematic/automated collection; manual one-off download not addressed; no redistribution or derived-use licence found | All automated requests timed out |
| 2 | BSE List of Scrips [BLOCKED] | Security code/ID/name, status, group, maybe ISIN/industry [S] | "All rights reserved"; no reuse licence; BSE sells data | 403 |
| 3 | Wikidata [V] | Names, aliases, P414 exchange + P249 ticker qualifier, ISIN (P946), LEI (P1278) | **CC0** | Thin coverage (2026-12-15): 202 NSE items (186 with ticker), 90 BSE (77), 93 INE ISINs, 135 Indian LEIs. WDQS: 60 s timeout, 60 s processing per minute per UA+IP, 5 parallel, honour 429. UA policy: "client/version (contact) library/version", include "bot"; generic UAs blocked |
| 4 | GLEIF LEI [V] | 418,951 Indian LEI records (all statuses), legal names/addresses, ISIN<->LEI mapping | **CC0**; no endorsement implication, no logo, don't circumvent restrictions | API rate limit unpublished; Golden Copy bulk 3x/day with deltas |
| 5 | OpenFIGI [V] | ISIN -> FIGI/ticker/exchange mapping | FIGIs public domain; reuse terms for returned ticker/name fields unclear | 25 req/min without key, 250/min with free key |
| 6 | SEC company_tickers(_exchange).json [V] | US registrant tickers + CIK (incl. Indian ADRs: Infosys, Wipro, HDFC Bank, ICICI Bank) | Public information, may be redistributed; citation requested; no seal/logo | 10 req/s, declared UA |
| 7a | GICS [S] | Sector classification | Proprietary (MSCI/S&P); licence required; no derivatives | Not usable |
| 7b | NSE Indices industry classification [S] | 4 levels (12/22/~59/~197) | No reuse licence found; company mapping unavailable | NSE terms |
| 7c | NIC 2008 (MoSPI) / ISIC Rev.4 | Economic activity codes | GODL-India may apply (unconfirmed for the PDF); UNSD licence unverified | n/a |
| 7d | NAICS | US industry codes | Likely public domain (unverified) | census.gov 403 |
| 8a | ISO 3166/4217 [S] | Country/currency codes | Reportedly free to use; current terms unverifiable | iso.org 403 |
| 8b | SIX ISO 4217 lists [V] | Currency lists XLS/XML, free | No specific licence stated | n/a |
| 8c | UN M49 [V] | Country codes + regions | No licence stated | n/a |
| 8d | Unicode CLDR [V] | Region/currency codes + localised names | **Unicode License V3** (keep notice) | n/a |
| 9 | Commodities | HS (WCO): all rights reserved, licence for commercial use. UN CPC 2.1: free download, licence unverified. Wikidata commodity items: CC0 | | |
| 10a | RBI lists [V] | NBFC/ARC registry (Excel, 30 Sep 2026), scheduled banks PDF | Reproduce accurately, unmodified, with acknowledgement; no caching/framing; deep links need permission | n/a |
| 10b | SEBI intermediaries [V] | Recognised intermediaries by category | Reproduction free **after permission by email**, with acknowledgement | Download format unverified |

## Best clearly licensed options
Wikidata (CC0) · GLEIF (CC0) · Unicode CLDR (Unicode V3) · SEC company tickers (public, cite) · RBI lists (unmodified + acknowledgement) · OpenFIGI (FIGIs public domain; other fields unclear).

## Gaps
No clearly licensed free source maps **all** NSE/BSE listed companies to tickers, and none gives a company-to-sector mapping. Wikidata covers only ~200 large caps. GICS and NSE sector mappings are not usable.
