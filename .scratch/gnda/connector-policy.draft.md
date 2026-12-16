# GNDA Connector Policy: DRAFT (design artefact from grilling Q17; ADR-0018)

## Health model
- States: HEALTHY | DEGRADED | SILENT_FEED | FAILING | BLOCKED | DISABLED. Operational = (HEALTHY or DEGRADED) AND permissions valid AND freshness satisfied. New Connectors are not operational until their initial health + freshness checks pass.
- Indicators tracked separately: connectivity, content freshness, collection permission, operational eligibility, last successful fetch, last newly discovered Article, latest source publication timestamp.
- HTTP success never implies operational or fresh.

## Expected Cadence and silent feeds
- Configured per Connector from publication type, observed history, official schedules, weekends, public holidays, market holidays and irregular official publishing.
- SILENT_FEED when the newest valid publication is older than ~3x the expected maximum gap (configurable). Media and official sources get different thresholds.
- Freshness is reset only by a genuinely new valid Article, never by repeated 200s, unchanged ETags or redelivered old items.

## Retries and circuit breaker
- Bounded exponential backoff with jitter for timeouts, network errors and 5xx, within per-Connector retry limits, the cycle time budget, host request limits and lease constraints.
- Circuit breaker CLOSED -> OPEN -> HALF_OPEN probe -> CLOSED, persisted across restarts. Automatic recovery only if the source is still authorised and the probe succeeds.

## Rate limits
- 429: honour Retry-After (delta-seconds or HTTP-date); never retry early; persist the next permitted request time; lower frequency after repeated limits. Missing/invalid Retry-After -> conservative configurable backoff.
- Never bypass limits with other accounts, keys, IPs or identities.

## Restrictions (-> BLOCKED)
- Triggers: 401/403, CAPTCHA/anti-bot challenge, robots.txt disallow, explicit publisher restriction, unexpected authentication, revoked permission.
- Actions: set BLOCKED, suspend, create a Terms Review record with reason + evidence, reactivate only with authorised human approval.
- Approved authenticated APIs: tell an expired credential apart from publisher-level denial; suspend and request legitimate credential maintenance.
- Forbidden: rotating proxies, evasion VPNs, IP rotation, User-Agent impersonation, CAPTCHA solving, fingerprint manipulation, unauthorised scraping, hidden/undocumented endpoints used to evade restrictions.

## Endpoints and redirects
- 404/410 -> endpoint review. Same-host redirects only within the approved scope; record permanent redirects for registry review. Cross-domain redirects stop pending Terms Review. Guard against loops, too many redirects and SSRF. Redirects never extend permissions.

## Parsing
- Validate RSS/Atom/XML/JSON. Handle malformed documents, missing/renamed fields, bad encoding, invalid timestamps, duplicate IDs, unexpected types, oversized responses and HTML/challenge pages.
- Quarantine invalid items with reasons where storage permissions allow; never keep restricted content in logs or quarantine. Continue with valid items. Whole-response failure or significant schema drift -> mark the Connector and create a review record.

## Limits and floods
- Configurable: max Articles per Connector per cycle, max response size, max processing time, max quarantine size, max retries, max backfill workload.
- Stable identity + duplicate detection stop feed resets or GUID churn from creating Events. Defer excess only when it can really be fetched later; otherwise record a possible collection gap.

## Responsible collection
- ETag/If-None-Match and Last-Modified/If-Modified-Since where supported; at most one concurrent request per host; per-Connector minimum poll intervals; truthful, stable bot identification with project contact; robots.txt cached with configurable expiry and rechecked when required. A permissive robots.txt is NOT a reuse licence. Technical restrictions and Terms Review decisions both apply.

## Gaps and recovery
- Persistent per-Connector checkpoints.
- GDELT: track processed file timestamps, find missing intervals, backfill permitted archives within limits, no duplicate processing, record unrecoverable gaps.
- RSS: older items may vanish; recover only through approved mechanisms; record possible missed Articles; never claim complete recovery without evidence. Current collection takes priority over backfill.

## Cycle isolation and statuses
- One Connector's failure never ends the cycle. Statuses: SUCCESS (all eligible scheduled tasks succeeded) | PARTIAL (some failed, useful work done) | FAILED (no meaningful collection or critical infrastructure failure) | SKIPPED (lease, scheduling or safety condition). Persist metrics, failures, retries, deferred work and gaps.

## Dashboard (Agent Control Centre)
- Source Coverage per Connector: health state, operational eligibility, last successful fetch, last new Article, latest source publication time, current error, consecutive failures, breaker state, next permitted retry, outstanding Terms Review, gap info.
- Agent Operations: collector health, cycle results, failure trends. Bell panel: newly BLOCKED/SILENT_FEED Connectors. Stale warnings.
- The dashboard detects a stopped collector from persisted heartbeat + cycle timestamps. v1 has dashboard-only visibility (documented limitation); no paid monitoring, mandatory email or push. Future monitoring can plug in.

## Required test fixtures (CI, no live publisher calls)
HTTP 200 with frozen content; repeated unchanged RSS; legitimately quiet official Publications; weekends/market holidays; 429 + Retry-After; timeouts; 500/503; 401/403; CAPTCHA/challenge pages; robots.txt changes; same-host and cross-domain redirects; malformed XML/JSON; schema changes; duplicate GUIDs and floods; collector restarts; partial cycles; missed intervals; approved GDELT backfill; unrecoverable RSS gaps; circuit breaker recovery.
