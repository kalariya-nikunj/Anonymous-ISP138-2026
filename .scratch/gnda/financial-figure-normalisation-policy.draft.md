# Financial Figure Normalisation Policy: DRAFT (grilling Q20; ADR-0021)
A shared deterministic engine reusable by future GFAC Agents. Versioned as the Normalisation Policy Version.

## Figure record
original source text (where storage permitted) · canonical value (Python Decimal, never binary float) · currency (ISO 4217) · unit (%, percentage points, bps, barrels, tonnes, shares…) · original scale · normalised scale · precision qualifier · lower/upper bounds · measurement context (metric, e.g. revenue, net profit, repo rate, issue size; and kind: REPORTED | ESTIMATE | FORECAST | REVISED | ACTUAL) · associated Entity · reporting period (see fiscal rules) · supporting Article Revision ref · policy version.

## Parsing
- Scales: thousand, lakh, crore, million, billion, trillion; abbreviations k, lakh/lac, cr, mn, bn, tn (and common variants).
- Number formats: Indian grouping (10,24,500) and international (1,024,500); decimals; currency symbols/codes (₹, Rs, INR, $, US$, USD, €…).
- Negatives, accounting parentheses "(1,200)", ranges ("₹371–390"), approximations ("nearly", "about"), bounds ("over", "at least", "up to").
- Never invent a missing currency, scale or unit; leave the field null and the comparison outcome INSUFFICIENT_CONTEXT.

## Exact conversions
1 lakh = 100,000 · 1 crore = 10,000,000 · 100 crore = 1 billion · ₹500 crore = ₹5 billion · 100 bps = 1 percentage point · 25 bps = 0.25 percentage points.
Percentage change ≠ percentage-point change (5% -> 6% = +1 pp = +100 bps = +20% relative).

## Precision qualifiers
EXACT | APPROXIMATE | LOWER_BOUND | UPPER_BOUND | RANGE. Approximate values compared with configurable metric-specific tolerances. Bounds conflict only when violated.

## Comparison
Compare only when Entity, metric, currency, unit, reporting period and measurement context (incl. kind) are compatible. Outcomes: EQUIVALENT | COMPATIBLE | CONFLICTING | NOT_COMPARABLE | INSUFFICIENT_CONTEXT. Not every numerical difference is a contradiction (estimate vs actual, revised vs original, different periods). No cross-currency conversion; mixed currencies -> NOT_COMPARABLE.

## Fiscal periods
Each period-bound fact keeps: original label ("Q3 FY27") · resolved start/end dates where available · resolution method · fiscal calendar provenance · resolution status (RESOLVED | UNRESOLVED). Resolve only from verified issuer-specific Fiscal Calendar records (Entity Master Registry): FY start/end, naming convention (FY named by ending year or starting year), quarterly/annual periods, historical changes, 52/53-week years, sources, validity periods. Never assume all Indian companies share one calendar. Uncertain calendar or naming -> keep the label, mark UNRESOLVED. No contradiction across incompatible periods.

## Dates and times
Publication-level config: date convention (day-first etc.), default IANA time zone, timestamp precision, source formatting rules. Timezone-aware datetimes; IANA identifiers; UTC storage; IST display default; original timestamp + source time zone + resolution provenance kept where permitted. Distinct timestamps: Occurrence Time, Article Publication Time, Article Update Time, Collection Time, Event Processing Time (never interchangeable). Missing time zone -> Publication default only when appropriate, inference recorded. Ambiguous/incomplete dates stay inferred, date-only or unknown. Relative times computed at display. DST and calendar boundaries handled.

## Display
INR in Indian grouping (₹10,24,500); crore/lakh shown as written where used; foreign amounts in original currency; unavailable values never shown as zero.

## Tests (part of Q19 gates)
Lakh/crore/million/billion conversions; Indian + international grouping; Decimal precision; % vs pp; bps; negatives; approximations and ranges; bounds; mixed currencies; different periods; Indian + international fiscal calendars; ambiguous dates; missing time zones; DST; UTC->IST; date-only Events; synthetic or permitted fixtures only.
