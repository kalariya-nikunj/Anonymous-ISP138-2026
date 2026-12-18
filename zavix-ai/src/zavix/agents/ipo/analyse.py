"""Agent 07 calculations.

Quarantine rule: nothing in this module reads a grey-market premium. The only
grey-market function counts quotes so the report can say they exist and were
not used. Listing scenarios take the user's percentages and nothing else.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from statistics import median

from zavix.core.money import to_paise
from zavix.core.timeutil import IST, parse_utc_iso

from .models import IpoFile, OfferDocument, Settings, SubscriptionSnapshot

PCT = Decimal("0.01")
CRORE = Decimal(10_000_000)
TERMS = [("price_band_low", "price band low ₹"), ("price_band_high", "price band high ₹"), ("lot_size", "lot size"),
         ("open_date", "opens"), ("close_date", "closes"), ("listing_date", "lists"),
         ("fresh_issue_crore", "fresh issue ₹ crore"), ("ofs_crore", "offer for sale ₹ crore"),
         ("post_issue_shares", "post-issue shares"), ("net_profit_crore", "net profit ₹ crore")]


def q(x: Decimal) -> Decimal:
    return x.quantize(PCT, rounding=ROUND_HALF_UP)


@dataclass
class IssueView:
    doc: OfferDocument
    status: str  # upcoming / open / closed / listed
    changes: list[str] = field(default_factory=list)
    replaced_versions: list[int] = field(default_factory=list)
    total_crore: Decimal = Decimal(0)
    ofs_share_pct: Decimal = Decimal(0)
    uses_total_crore: Decimal = Decimal(0)
    mcap_crore: Decimal | None = None
    pe: Decimal | None = None
    pe_note: str = ""
    price_to_sales: Decimal | None = None
    peer_median_pe: Decimal | None = None
    min_application_paise: int = 0
    subscription: SubscriptionSnapshot | None = None
    subscription_age_hours: Decimal | None = None
    flags: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    scenarios: list[tuple[str, int, int]] = field(default_factory=list)  # (label, listing price paise, gain per lot)
    grey_market_quotes: int = 0


def latest_document(data: IpoFile, issue_id: str, as_of: datetime) -> tuple[OfferDocument | None, list[OfferDocument]]:
    known = sorted((d for d in data.documents if d.issue_id == issue_id and parse_utc_iso(d.filed_at) <= as_of),
                   key=lambda d: (d.version, d.filed_at))
    return (known[-1], known[:-1]) if known else (None, [])


def status_on(doc: OfferDocument, as_of: datetime) -> str:
    day = as_of.astimezone(IST).date()
    if day < doc.open_date:
        return "upcoming"
    if day <= doc.close_date:
        return "open"
    if doc.listing_date and day >= doc.listing_date:
        return "listed"
    return "closed"


def describe_changes(old: OfferDocument, new: OfferDocument) -> list[str]:
    out = [f"{label}: {getattr(old, name)} → {getattr(new, name)}"
           for name, label in TERMS if getattr(old, name) != getattr(new, name)]
    if [u.model_dump() for u in old.uses_of_fresh_issue] != [u.model_dump() for u in new.uses_of_fresh_issue]:
        out.append("uses of the fresh issue changed")
    return out


def count_grey_market(data: IpoFile, issue_id: str, as_of: datetime) -> int:
    """The ONLY grey-market function: a count. Premiums are never read."""
    return sum(1 for g in data.grey_market if g.issue_id == issue_id and parse_utc_iso(g.observed_at) <= as_of)


def listing_scenarios(issue_price: Decimal, lot_size: int, assumptions: list[Decimal]) -> list[tuple[str, int, int]]:
    """Pure arithmetic on the user's own what-if listing moves. Signature has no place for market chatter."""
    base = to_paise(issue_price)
    rows = []
    for a in assumptions:
        price = int((Decimal(base) * (1 + a / 100)).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        rows.append((f"{a:+}%", price, (price - base) * lot_size))
    return rows


def analyse_issue(data: IpoFile, issue_id: str, as_of: datetime, s: Settings,
                  assumptions: list[Decimal] | None = None) -> IssueView | None:
    doc, older = latest_document(data, issue_id, as_of)
    if doc is None:
        return None
    v = IssueView(doc, status_on(doc, as_of))
    if older:
        v.replaced_versions = [d.version for d in older]
        v.changes = describe_changes(older[-1], doc)
        v.flags.append(f"Terms corrected by {doc.doc_type} v{doc.version} filed {doc.filed_at[:10]}; "
                       "all figures use the corrected terms")

    v.total_crore = doc.fresh_issue_crore + doc.ofs_crore
    if v.total_crore > 0:
        v.ofs_share_pct = q(doc.ofs_crore / v.total_crore * 100)
        if v.ofs_share_pct >= s.ofs_share_flag_pct:
            v.flags.append(f"{v.ofs_share_pct}% of the issue is offer-for-sale: that money goes to selling "
                           "shareholders, not to the company")
    v.uses_total_crore = sum((u.crore for u in doc.uses_of_fresh_issue), Decimal(0))
    if doc.fresh_issue_crore > 0 and abs(v.uses_total_crore - doc.fresh_issue_crore) > s.objects_tolerance_crore:
        v.flags.append(f"Stated uses add up to ₹{v.uses_total_crore} crore, not the fresh issue of "
                       f"₹{doc.fresh_issue_crore} crore")

    price = doc.price_band_high
    v.mcap_crore = q(price * doc.post_issue_shares / CRORE)
    if doc.net_profit_crore > 0:
        v.pe = q(v.mcap_crore / doc.net_profit_crore)
    else:
        v.pe_note = "not meaningful: the company made a loss"
        v.flags.append("Loss-making in the latest full year")
    if doc.revenue_crore > 0:
        v.price_to_sales = q(v.mcap_crore / doc.revenue_crore)
    if doc.peers:
        v.peer_median_pe = q(Decimal(str(median(p.pe for p in doc.peers))))
        if v.pe is not None and v.pe >= v.peer_median_pe * s.pe_vs_peer_ratio:
            v.flags.append(f"P/E {v.pe} at the top of the band is at least {s.pe_vs_peer_ratio}x the peer median "
                           f"{v.peer_median_pe}")
    else:
        v.gaps.append(f"{doc.company}: no listed peers named in the document - no peer comparison")
    if doc.promoter_post_issue_pct is not None and doc.promoter_post_issue_pct < s.promoter_post_issue_flag_pct:
        v.flags.append(f"Promoters will hold {doc.promoter_post_issue_pct}% after the issue")
    if doc.board == "sme":
        v.flags.append("SME issue: much larger minimum application, usually thinner trading after listing, "
                       "and different exchange rules - check the current SEBI/exchange SME framework")
    v.min_application_paise = to_paise(price) * doc.lot_size

    snaps = sorted((x for x in data.subscriptions if x.issue_id == issue_id and parse_utc_iso(x.taken_at) <= as_of),
                   key=lambda x: x.taken_at)
    if snaps:
        v.subscription = snaps[-1]
        v.subscription_age_hours = q(Decimal((as_of - parse_utc_iso(snaps[-1].taken_at)).total_seconds()) / 3600)
        if v.status == "open" and v.subscription_age_hours > s.subscription_stale_hours:
            v.gaps.append(f"{doc.company}: latest subscription figures are {v.subscription_age_hours} hours old")
    elif v.status in ("open", "closed", "listed"):
        v.gaps.append(f"{doc.company}: no subscription figures known")

    if assumptions and v.status != "listed":  # once listed, the listing price is a fact, not a scenario
        v.scenarios = listing_scenarios(price, doc.lot_size, assumptions)
    v.grey_market_quotes = count_grey_market(data, issue_id, as_of)
    return v


def analyse_all(data: IpoFile, as_of: datetime, s: Settings,
                assumptions: list[Decimal] | None = None) -> list[IssueView]:
    ids = list(dict.fromkeys(d.issue_id for d in data.documents))
    views = [analyse_issue(data, i, as_of, s, assumptions) for i in ids]
    return [v for v in views if v is not None]
