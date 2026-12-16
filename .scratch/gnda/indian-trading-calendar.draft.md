# Indian Market Session Context and Trading Calendar: DRAFT (grilling Q20; ADR-0021)

## Session context engine (deterministic)
- v1 default market context: the regular Indian cash-equity session. Session schedules are configurable per exchange, never hardcoded universally.
- States: PRE_OPEN (the exchange's official pre-open session only) | MARKET_HOURS | POST_CLOSE | CLOSED_BEFORE_SESSION (closed hours before pre-open on a trading day) | CLOSED_WEEKEND | CLOSED_HOLIDAY | SPECIAL_SESSION | UNKNOWN.
- Each Financial Event records: session context · exchange/calendar used · occurrence timestamp used · timestamp provenance · publication-time fallback flag · relevant session open/close times · next scheduled regular opening · Trading Calendar Version · calendar source refs.
- Date-only Events: no intraday classification; UNKNOWN or an explicitly flagged publication-time-based classification.
- During an active session: distinguish the current session from the next scheduled session. The next opening is not the first opportunity to execute a trade.
- Factual only; never a bullish/bearish or impact signal (ADR-0011).

## Calendar records (manually curated, versioned)
exchange identifier · session date · trading holiday status · regular session times · special session times · official supporting reference (holiday circular/announcement) · last verification date · calendar version. Supports exceptional/special sessions, emergency closures and changed hours. Built by humans from permitted official announcements; no restricted exchange datasets downloaded or redistributed. Unverified future dates -> next-session estimate marked UNVERIFIED or UNAVAILABLE, never guaranteed.

## Problem-statement example
Fed announcement after the Indian close -> collected from an approved source -> verified Financial Event -> POST_CLOSE (if the occurrence timestamp supports it) -> next scheduled Indian opening recorded -> Event Document + outbox update to downstream Agents. GNDA predicts nothing about Indian prices; impact analysis is downstream.

## Dashboard
Market News filter chips: during market hours · before open · after close · weekend · holiday · unknown session. Event Detail modal: original + normalised figures, original currency, fiscal period + resolved dates, original source timestamp, IST timestamp, session context, next scheduled opening, timestamp + calendar provenance.

## Tests
Opening/closing boundaries, weekends, holidays, special sessions, missing/outdated calendar data, late-arriving Articles and publication-time fallbacks, DST in foreign source time zones.
