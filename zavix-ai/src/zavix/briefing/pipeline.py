"""Run the research agents for one as-of time.

Order: 01 events -> 02 India impact -> 05 company & fund (its FRESH fund look-through feeds 03) ->
06 technical -> 07 IPO -> 04 reviews every claim -> review gate -> 03 portfolio & risk.
"""

from __future__ import annotations

import hashlib
import json
import time
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Callable

from zavix.core.timeutil import to_utc_iso

from zavix.agents import company_fund, event_intel, evidence_review, india_impact, ipo, portfolio_risk, technical
from zavix.agents.company_fund import cli as fundamentals_cli
from zavix.agents.company_fund.models import load_file as load_fundamentals
from zavix.agents.company_fund.report import Fundamentals
from zavix.agents.event_intel.digest import Digest, build_digest
from zavix.agents.event_intel.sources import load_registry
from zavix.agents.event_intel.store import connect as connect_events
from zavix.agents.evidence_review.adapters import claims_from_digest, claims_from_impact, evidence_from_scenario
from zavix.agents.evidence_review.adapters_specialists import (evidence_from_fundamentals, evidence_from_ipo,
                                                              evidence_from_prices, specialist_05, specialist_06,
                                                              specialist_07)
from zavix.agents.evidence_review.models import Claim, ClaimReview, Evidence, Verdict
from zavix.agents.evidence_review.registry import EvidenceRegistry
from zavix.agents.evidence_review.review import review_all
from zavix.agents.india_impact import cli as impact_cli
from zavix.agents.india_impact.analyse import analyse as analyse_impact
from zavix.agents.india_impact.models import ImpactReport, Scenario, load_map
from zavix.agents.ipo.analyse import IssueView, analyse_all as analyse_ipos
from zavix.agents.ipo.models import load_file as load_ipos
from zavix.agents.ipo.models import load_settings as load_ipo_settings
from zavix.agents.portfolio_risk.analyse import RiskReport
from zavix.agents.portfolio_risk.analyse import analyse as analyse_risk
from zavix.agents.portfolio_risk.inputs import load_prices, load_profiles
from zavix.agents.technical import cli as technical_cli
from zavix.agents.technical.analyse import TechView
from zavix.agents.technical.models import load_file as load_bars
from zavix.agents.technical.models import load_settings as load_tech_settings
from zavix.portfolio.store import connect as connect_portfolio

from . import BRIEFING_VERSION
from .extract import Extraction, signals_from_digest


@dataclass
class BriefingInputs:
    as_of: datetime
    events_db: Path
    signal_files: list[Path] = field(default_factory=list)
    portfolio_db: Path | None = None
    book: str | None = None
    prices: Path | None = None
    profile: str = "balanced"
    lookback_hours: int = 24
    fundamentals: Path | None = None  # Agent 05 data file
    bars: Path | None = None  # Agent 06 data file
    ipos: Path | None = None  # Agent 07 data file
    news: Path | None = None  # synthetic market news desk (media items; Agent 04 checks every number)


@dataclass
class Briefing:
    inputs: BriefingInputs
    digest: Digest
    extraction: Extraction
    impact: ImpactReport  # after the review gate
    risk: RiskReport | None
    reviews: dict[str, ClaimReview]
    contradictions: list[str]
    modes: set[str]
    run_record: dict
    fundamentals: Fundamentals | None = None
    technical: list[TechView] = field(default_factory=list)
    ipos: list[IssueView] = field(default_factory=list)
    focus: set[str] | None = None  # instruments held or watched; None = no portfolio, show all
    news: list[dict] = field(default_factory=list)  # synthetic news items known by the as-of time

    def verdict(self, claim_id: str) -> Verdict | None:
        r = self.reviews.get(claim_id)
        return r.verdict if r else None

    def shown(self, prefix: str) -> list[ClaimReview]:
        """Claims from one agent that the reviewer released or qualified, in a stable order."""
        return [r for cid, r in self.reviews.items() if cid.startswith(prefix) and r.verdict <= Verdict.QUALIFY]


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _focus(portfolio_db: Path, book: str) -> tuple[set[str], dict[str, str]]:
    """Instrument ids held in the book or on any watchlist, and ISIN -> name of the directly held ones."""
    conn = connect_portfolio(portfolio_db)
    try:
        return _focus_rows(conn, book)
    finally:
        conn.close()


def _focus_rows(conn, book: str) -> tuple[set[str], dict[str, str]]:
    held = conn.execute("SELECT DISTINCT i.instrument_id, i.isin, i.name FROM lots l JOIN instruments i "
                        "ON i.instrument_id = l.instrument_id WHERE l.book_id = ?", (book,)).fetchall()
    watched = {r[0] for r in conn.execute("SELECT instrument_id FROM watchlist_items")}
    return {r["instrument_id"] for r in held} | watched, {r["isin"]: r["name"] for r in held}


StepReporter = Callable[[str, str, float, dict], None]  # (agent, title, seconds, facts)


def run(inputs: BriefingInputs, on_step: StepReporter | None = None) -> Briefing:
    """`on_step`, if given, is told after each stage which agent ran, how long it took and what it produced
    (used by the expo showcase to show the real pipeline step by step)."""
    clock = [time.perf_counter()]

    def mark(agent: str, title: str, facts: dict) -> None:
        now = time.perf_counter()
        if on_step:
            on_step(agent, title, now - clock[0], facts)
        clock[0] = now

    if not Path(inputs.events_db).exists():
        raise FileNotFoundError(f"{inputs.events_db} not found - collect events first (zavix-events ...)")
    if (inputs.portfolio_db is None) != (inputs.book is None) or (inputs.book and inputs.prices is None):
        raise ValueError("a portfolio needs --portfolio-db, --book and --prices together")
    as_of = inputs.as_of
    sources = load_registry()
    events = connect_events(inputs.events_db)
    prices = load_prices(inputs.prices) if inputs.prices else None
    focus, direct = _focus(inputs.portfolio_db, inputs.book) if inputs.portfolio_db else (None, None)

    # Agent 01
    digest = build_digest(events, sources, as_of, timedelta(hours=inputs.lookback_hours))
    mark("01", "Collected and de-duplicated official releases",
         {"new": len(digest.new), "revised": len(digest.revised), "gaps": len(digest.gaps)})

    # Agent 01 -> 02: rate decisions read from official releases, plus signal files supplied by the user
    extraction = signals_from_digest(events, digest)
    scenarios = [impact_cli.load_scenario(p) for p in inputs.signal_files]
    modes = set(digest.modes) | {s.mode for s in scenarios}
    mode = "FIXTURE" if "FIXTURE" in modes else ("MANUAL" if "MANUAL" in modes else "LIVE")
    checked = set(extraction.checked_drivers).union(*(s.checked_drivers for s in scenarios)) if scenarios \
        else set(extraction.checked_drivers)
    combined = Scenario(mode=mode, description="combined briefing signals", default_as_of=to_utc_iso(as_of),
                        checked_drivers=sorted(checked),
                        signals=extraction.signals + [sig for s in scenarios for sig in s.signals])
    impact = analyse_impact(combined, load_map(), as_of)
    mark("02", "Traced driver changes to Indian sectors",
         {"signals": len(impact.notes), "auto_read_decisions": len(extraction.signals),
          "sector_effects": sum(len(n.effects) for n in impact.analysed)})

    registry = EvidenceRegistry(events_db=events, sources=sources)
    for s in scenarios:
        registry.add(evidence_from_scenario(s))
    claims = claims_from_digest(digest) + claims_from_impact(impact)

    # Agent 01 also reads the synthetic news desk: each story is a MEDIA claim whose evidence holds the true data numbers
    news_items: list[dict] = []
    if inputs.news:
        nd = json.loads(Path(inputs.news).read_text(encoding="utf-8"))
        if nd.get("mode") != "SYNTHETIC":
            raise ValueError("the news file must be marked SYNTHETIC")
        modes.add("SYNTHETIC")
        t_as_of = to_utc_iso(as_of)
        for n in nd["news"]:
            if n["publishedAt"] > t_as_of:
                continue  # not yet published at the report time
            news_items.append(n)
            registry.add([Evidence(evidence_id=f"NEWS:{n['id']}", source_kind="media", observed_at=n["publishedAt"],
                                   values=[Decimal(v) for v in n["values"]], root=n["id"], mode="SYNTHETIC")])
            claims.append(Claim(claim_id=f"A01N:{n['id']}", produced_by=event_intel.AGENT_NAME, kind="fact",
                                text=n["headline"], evidence_ids=[f"NEWS:{n['id']}"], as_of=t_as_of))
        mark("01", "Read the synthetic news desk (media reports)", {"stories": len(news_items)})

    # Agents 05, 06, 07 (each optional)
    fundamentals, tech_views, ipo_views = None, [], []
    if prices:
        registry.add(evidence_from_prices(prices))
    if inputs.fundamentals:
        fdata = load_fundamentals(inputs.fundamentals)
        modes.add(fdata.mode)
        fundamentals = fundamentals_cli.build(fdata, as_of, prices, direct)
        registry.add(evidence_from_fundamentals(fdata))
        c05, e05 = specialist_05(fdata, fundamentals, prices, focus)
        registry.add(e05)
        claims += c05
        mark("05", "Analysed company results and fund factsheets",
             {"companies": sum(1 for c in fundamentals.companies if c.latest), "funds": len(fundamentals.funds),
              "claims": len(c05)})
    if inputs.bars:
        bdata = load_bars(inputs.bars)
        modes.add(bdata.mode)
        tech_views = technical_cli.build(bdata, as_of, inputs.fundamentals)
        c06, e06 = specialist_06(tech_views, as_of, load_tech_settings(), bdata.mode, focus)
        registry.add(e06)
        claims += c06
        mark("06", "Read price charts (split-adjusted daily bars)",
             {"charted": sum(1 for v in tech_views if v.close is not None), "claims": len(c06)})
    if inputs.ipos:
        idata = load_ipos(inputs.ipos)
        modes.add(idata.mode)
        ipo_views = analyse_ipos(idata, as_of, load_ipo_settings())
        registry.add(evidence_from_ipo(idata))
        c07, e07 = specialist_07(ipo_views, as_of, idata.mode)
        registry.add(e07)
        claims += c07
        mark("07", "Read IPO offer documents", {"ipos": len(ipo_views), "claims": len(c07)})

    # Agent 04 reviews every claim from every agent, together (so contradictions across agents are seen)
    reviews, contradictions = review_all(claims, registry)
    by_id = {r.claim.claim_id: r for r in reviews}
    mark("04", "Reviewed every claim against its evidence",
         {"claims": len(reviews), **{v.word: sum(r.verdict == v for r in reviews) for v in Verdict},
          "contradictions": len(contradictions)})

    # Review gate: Agent 03 only sees sector notes the reviewer released or qualified
    gated = impact.model_copy(deep=True)
    for note in gated.notes:
        sid = f"A02:{note.signal.signal_id}/v{note.signal.version}"
        fact_ok = by_id[f"{sid}:fact"].verdict <= Verdict.QUALIFY
        note.effects = [e for e in note.effects
                        if fact_ok and by_id[f"{sid}:{e.sector}"].verdict <= Verdict.QUALIFY]

    # Fund look-through for Agent 03: only fresh factsheets whose exposure claim passed review
    lookthrough = {}
    if fundamentals:
        for f in fundamentals.funds:
            v = by_id.get(f"A05F:{f.fund_id}:exposure")
            if f.current_sectors is not None and v is not None and v.verdict <= Verdict.QUALIFY:
                lookthrough[f.fund_id] = f.current_sectors

    # Agent 03
    risk = None
    if inputs.portfolio_db:
        profiles = load_profiles()
        if inputs.profile not in profiles:
            raise ValueError(f"unknown profile {inputs.profile!r}")
        modes.add(prices.mode)
        pconn = connect_portfolio(inputs.portfolio_db)
        try:
            risk = analyse_risk(pconn, inputs.book, prices, profiles[inputs.profile], as_of, impact=gated,
                                lookthrough=lookthrough)
        finally:
            pconn.close()

    if risk is not None:
        mark("03", "Valued the portfolio and checked risk limits",
             {"holdings": len(risk.holdings), "warnings": len(risk.breaches), "matches": len(risk.impact)})
    record = _run_record(inputs, events, digest, extraction, impact, risk, reviews, modes, lookthrough,
                         fundamentals, tech_views, ipo_views)
    events.close()  # everything needed has been read; don't keep the file locked (Windows)
    return Briefing(inputs, digest, extraction, gated, risk, by_id, contradictions, modes, record,
                    fundamentals, tech_views, ipo_views, focus, news_items)


def _run_record(inputs: BriefingInputs, events: sqlite3.Connection, digest, extraction, impact, risk, reviews,
                modes, lookthrough, fundamentals, tech_views, ipo_views) -> dict:
    """Everything needed to reproduce or audit this briefing later (blueprint: agent_runs)."""
    t = to_utc_iso(inputs.as_of)
    runs = events.execute("SELECT COUNT(*), MAX(run_id) FROM collection_runs WHERE observed_at<=?", (t,)).fetchone()
    files = list(inputs.signal_files) + [p for p in (inputs.prices, inputs.fundamentals, inputs.bars, inputs.ipos, inputs.news) if p]
    return {
        "briefing_version": BRIEFING_VERSION,
        "as_of_utc": t,
        "lookback_hours": inputs.lookback_hours,
        "data_modes": sorted(modes),
        "agents": {
            event_intel.AGENT_NAME: event_intel.AGENT_VERSION,
            india_impact.AGENT_NAME: india_impact.AGENT_VERSION,
            portfolio_risk.AGENT_NAME: portfolio_risk.AGENT_VERSION if risk else None,
            evidence_review.AGENT_NAME: evidence_review.AGENT_VERSION,
            company_fund.AGENT_NAME: company_fund.AGENT_VERSION if fundamentals else None,
            technical.AGENT_NAME: technical.AGENT_VERSION if tech_views else None,
            ipo.AGENT_NAME: ipo.AGENT_VERSION if ipo_views else None,
        },
        "rule_map_version": impact.map_version,
        "risk_profile": inputs.profile if risk else None,
        "fund_lookthrough": sorted(lookthrough),
        "inputs": {
            "events_db": {"path": str(inputs.events_db), "collection_runs_used": runs[0], "last_run_id": runs[1]},
            "files": [{"path": str(p), "sha256": _sha256(p)} for p in files],
            "portfolio": {"path": str(inputs.portfolio_db), "book": inputs.book} if risk else None,
        },
        "counts": {
            "new_releases": len(digest.new), "revisions": len(digest.revised), "older_first_seen": len(digest.backlog),
            "auto_signals": len(extraction.signals), "signals": len(impact.notes),
            "sector_effects": sum(len(n.effects) for n in impact.analysed),
            "reviewed_claims": len(reviews),
            **{f"claims_{v.word}": sum(r.verdict == v for r in reviews) for v in Verdict},
            "holding_matches": len(risk.impact) if risk else 0,
            "companies": sum(1 for c in fundamentals.companies if c.latest) if fundamentals else 0,
            "funds": len(fundamentals.funds) if fundamentals else 0,
            "charted": sum(1 for v in tech_views if v.close is not None),
            "ipos": len(ipo_views),
        },
    }
