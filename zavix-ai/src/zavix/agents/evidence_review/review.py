"""The review rules. Each check adds findings; the most severe finding decides the verdict.

| Check                         | Verdict  |
|-------------------------------|----------|
| citation not found            | reject   |
| evidence known after claim    | reject   |
| evidence dated after claim    | reject   |
| confidence/probability %      | reject   |
| no citation / only agent output | withhold |
| number not in evidence or its arithmetic | withhold |
| prediction (nothing evaluated yet) | withhold |
| cites a superseded version    | qualify  |
| only hand-entered data        | qualify  |
| number only in a calculation record (not rechecked) | qualify |
| calculation input missing or from the future | reject |
| media/aggregator only         | qualify  |
| inferred effect (untested)    | qualify  |
| contradicted by another claim | qualify  |
"""

from __future__ import annotations

import re
from bisect import bisect_left
from decimal import Decimal, InvalidOperation

from zavix.core.timeutil import fmt_ist, parse_utc_iso

from .models import Claim, ClaimReview, Evidence, Finding, Verdict
from .registry import EvidenceRegistry

R, Q, W, X = Verdict.RELEASE, Verdict.QUALIFY, Verdict.WITHHOLD, Verdict.REJECT
MAX_PAIR_POOL = 60  # percentages are re-derived from pairs only when the evidence holds this many values or fewer

_MONTHS = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
_NOT_AMOUNTS = [  # dates, times, ids and labels are not claims about quantities
    re.compile(rf"\b\d{{1,2}} (?:{_MONTHS})[a-z]* \d{{4}}\b"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}(?:T[\d:]+Z?)?\b"),
    re.compile(r"\b\d{1,2}:\d{2}\b"),
    re.compile(r"\bEV-\d{6}/v\d+\b"),
    re.compile(r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+\b"),  # FIXTURE-PRICE-0001, ZX-PAINTS
    re.compile(r"\bv\d+(?:\.\d+)*\b"),
    re.compile(r"\b(?:Agent|version|versions?) \d+\b", re.I),
    re.compile(r"(?<![\d,.₹])\b(?:19|20)\d{2}\b(?![.,]\d)"),  # bare years (not 2050.00 or ₹2,010)
]
_NUMBER = re.compile(r"(?<![\w.])[-+]?₹?\d[\d,]*(?:\.\d+)?%?")
_CONFIDENCE = [
    re.compile(r"\d+(?:\.\d+)?\s*%\s*(?:confidence|confident|probability|probable|chance|likelihood|likely|certain|sure)",
               re.I),
    re.compile(r"(?:confidence|probability|chance|likelihood|odds)\s*(?:of|is|at|:|=)?\s*(?:about\s+)?\d+(?:\.\d+)?\s*%",
               re.I),
]


def _num(token: str) -> Decimal | None:
    try:
        return Decimal(token.replace("₹", "").replace(",", "").rstrip("%"))
    except InvalidOperation:
        return None


def numbers_in(text: str) -> list[str]:
    for pattern in _NOT_AMOUNTS:
        text = pattern.sub(" ", text)
    return _NUMBER.findall(text)


def _pool(evidence: list[Evidence]) -> set[Decimal]:
    pool: set[Decimal] = set()
    for e in evidence:
        pool.update(e.values)
        pool.update(v for v in (_num(t) for t in _NUMBER.findall(e.text)) if v is not None)
    return pool


def _any_between(sorted_values: list[Decimal], lo: Decimal, hi: Decimal) -> bool:
    i = bisect_left(sorted_values, lo)
    return i < len(sorted_values) and sorted_values[i] <= hi


def _supported(token: str, pool: set[Decimal], positives: list[Decimal]) -> bool:
    """Is the number stated in the evidence, or a percentage the reviewer can re-derive from two stated values?

    Percent tokens are checked two ways, using the token's own precision (12.00% is checked to 0.005):
    - change: (b - a) / a x 100   e.g. a price move or year-on-year growth
    - ratio:  b / a x 100         e.g. a margin (EBITDA / revenue) or a share of a total
    `positives` is the sorted positive part of the pool, so this stays fast for thousands of values.
    """
    value = _num(token)
    if value is None:
        return True
    if abs(value) in pool or -abs(value) in pool:
        return True
    if not token.endswith("%") or len(positives) > MAX_PAIR_POOL:
        # With hundreds of close-together values (a price series), SOME pair explains almost any percentage,
        # so pairwise re-derivation would prove nothing. Such numbers must be stated or come from a calculation.
        return False
    half = Decimal(1).scaleb(value.as_tuple().exponent) / 2
    for v in {abs(value), -abs(value)}:
        for a in positives:
            change_lo, change_hi = a * (1 + (v - half) / 100), a * (1 + (v + half) / 100)
            ratio_lo, ratio_hi = a * (v - half) / 100, a * (v + half) / 100
            if _any_between(positives, change_lo, change_hi) or (v > 0 and _any_between(positives, ratio_lo, ratio_hi)):
                return True
    return False


def review_claim(claim: Claim, registry: EvidenceRegistry) -> ClaimReview:
    as_of = parse_utc_iso(claim.as_of)
    findings: list[Finding] = []
    found: list[Evidence] = []

    for pattern in _CONFIDENCE:
        m = pattern.search(claim.text)
        if m:
            findings.append(Finding(code="unsupported_confidence", verdict=X,
                                    message=f"states a confidence/probability figure ('{m.group(0)}') with no "
                                            "evaluated forecast record behind it"))
            break

    if not claim.evidence_ids:
        findings.append(Finding(code="no_citation", verdict=W, message="cites no evidence"))

    def check(eid: str, via: str = "") -> Evidence | None:
        e = registry.get(eid, as_of)
        where = f" (input of calculation '{via}')" if via else ""
        if e is None:
            findings.append(Finding(code="citation_not_found", verdict=X,
                                    message=f"cited evidence '{eid}'{where} does not exist (fabricated or wrong id)"))
            return None
        if parse_utc_iso(e.observed_at) > as_of:
            findings.append(Finding(code="future_information", verdict=X,
                                    message=f"'{eid}'{where} was first seen {fmt_ist(e.observed_at)}, after the "
                                            f"claim time {fmt_ist(as_of)}"))
            return None
        if e.published_at and parse_utc_iso(e.published_at) > as_of:
            findings.append(Finding(code="future_dated_evidence", verdict=X,
                                    message=f"'{eid}'{where} is dated {fmt_ist(e.published_at)}, after the claim time"))
            return None
        if e.superseded_by:
            findings.append(Finding(code="superseded_version", verdict=Q,
                                    message=f"'{eid}' was already replaced by '{e.superseded_by}' at the claim time"))
        return e

    computed: list[Evidence] = []
    for eid in claim.evidence_ids:
        e = check(eid)
        if e is None:
            continue
        if e.derived:
            computed.append(e)
            for iid in e.inputs:  # a calculation is only as good as its inputs
                inp = check(iid, via=eid)
                if inp is not None and all(x.evidence_id != inp.evidence_id for x in found):
                    found.append(inp)
        elif all(x.evidence_id != e.evidence_id for x in found):
            found.append(e)

    real = [e for e in found if e.source_kind != "agent_output"]
    if found and not real:
        findings.append(Finding(code="agent_output_only", verdict=W,
                                message="only cites another agent's output; agreement between agents is not evidence"))
    if real and all(e.self_reported for e in real):
        findings.append(Finding(code="self_reported", verdict=Q,
                                message="based only on data entered by hand in the same file; check it against "
                                        "an independent source"))
    if real and all(e.source_kind in ("media", "aggregator") for e in real):
        findings.append(Finding(code="media_only", verdict=Q,
                                message="supported only by media/aggregator reports; needs official confirmation"))

    if real:
        raw_pool = _pool(real)
        raw_pos = sorted(p for p in raw_pool if p > 0)
        not_raw = [t for t in numbers_in(claim.text) if not _supported(t, raw_pool, raw_pos)]
        if not_raw and computed:
            calc_pool = raw_pool | _pool(computed)
            calc_pos = sorted(p for p in calc_pool if p > 0)
            from_calc = [t for t in not_raw if _supported(t, calc_pool, calc_pos)]
            if from_calc:
                findings.append(Finding(code="computed_not_rechecked", verdict=Q,
                                        message=f"{', '.join(from_calc)} computed by the agent from the cited data; "
                                                "the reviewer did not recompute it"))
            not_raw = [t for t in not_raw if t not in from_calc]
        if not_raw:
            findings.append(Finding(code="unsupported_number", verdict=W,
                                    message=f"number(s) {', '.join(not_raw)} not found in the cited evidence "
                                            "or derivable from it"))
    elif computed and not found:
        findings.append(Finding(code="agent_output_only", verdict=W,
                                message="only cites a calculation with no checkable inputs"))

    if claim.kind == "prediction":
        findings.append(Finding(code="unevaluated_prediction", verdict=W,
                                message="forecasts are withheld until a back-tested forecast record exists"))
    elif claim.kind == "inferred_effect":
        findings.append(Finding(code="untested_hypothesis", verdict=Q,
                                message="an inference from a rule map that has not been back-tested"))

    verdict = max((f.verdict for f in findings), default=R)
    return ClaimReview(claim=claim, verdict=verdict, findings=findings,
                       independent_sources=len({e.root for e in real}))


def find_contradictions(reviews: list[ClaimReview]) -> list[str]:
    """Same subject, different direction, same claim time -> both claims are qualified."""
    groups: dict[tuple[str, str], list[ClaimReview]] = {}
    for r in reviews:
        if r.claim.subject and r.claim.direction and r.verdict < X:
            groups.setdefault((r.claim.subject, r.claim.as_of), []).append(r)
    notes = []
    for (subject, _), rs in groups.items():
        directions = {r.claim.direction for r in rs}
        if len(directions) > 1:
            ids = ", ".join(r.claim.claim_id for r in rs)
            note = f"{subject}: claims {ids} disagree ({' vs '.join(sorted(directions))})"
            notes.append(note)
            for r in rs:
                r.findings.append(Finding(code="contradiction", verdict=Q, message=note))
                r.verdict = max(r.verdict, Q)
    return notes


def review_all(claims: list[Claim], registry: EvidenceRegistry) -> tuple[list[ClaimReview], list[str]]:
    reviews = [review_claim(c, registry) for c in claims]
    return reviews, find_contradictions(reviews)
