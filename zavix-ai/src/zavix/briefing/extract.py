"""Turn official central-bank releases from Agent 01 into Agent 02 driver signals.

Deliberately narrow keyword rules, written out so they can be reviewed:
- only official sources, only a policy-decision release (not auctions, minutes, speeches)
- exactly one decision word group must match, otherwise no signal (and a gap is reported)
- the surprise is always 'unknown': a decision alone says nothing about expectations
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from zavix.agents.event_intel.digest import Digest, DigestEntry
from zavix.agents.india_impact.models import DriverSignal

RULES = {
    "us_policy_rate": {
        "publisher": "Federal Reserve Board",
        "is_decision": re.compile(r"\bFOMC statement\b", re.I),
        "words": {
            "hold": re.compile(r"\b(maintain|keep|leave)s?\b[^.]{0,80}\btarget range\b", re.I),
            "hike": re.compile(r"\b(raise|increase)[sd]?\b[^.]{0,80}\btarget range\b", re.I),
            "cut": re.compile(r"\b(lower|reduce|cut)[sd]?\b[^.]{0,80}\btarget range\b", re.I),
        },
    },
    "rbi_policy_rate": {
        "publisher": "Reserve Bank of India",
        "is_decision": re.compile(r"\b(monetary policy statement|policy repo rate)\b", re.I),
        "words": {
            "hold": re.compile(r"\bpolicy repo rate\b[^.]{0,60}\b(unchanged|keep|kept|retain|maintain)", re.I),
            "hike": re.compile(r"\b(increase|raise)[sd]?\b[^.]{0,40}\bpolicy repo rate\b", re.I),
            "cut": re.compile(r"\b(reduce|lower|cut)[sd]?\b[^.]{0,40}\bpolicy repo rate\b", re.I),
        },
    },
}


@dataclass
class Extraction:
    signals: list[DriverSignal]
    checked_drivers: list[str]
    gaps: list[str]


def _text(conn, e: DigestEntry) -> str:
    row = conn.execute("SELECT title, summary FROM event_versions WHERE event_id=? AND version_no=?",
                       (e.event_id, e.version_no)).fetchone()
    return f"{row['title']} {row['summary']}"


def signals_from_digest(conn, digest: Digest) -> Extraction:
    signals, gaps, checked = [], [], set()
    for driver, rule in RULES.items():
        # "checked" only if a source from that publisher collected successfully by the as-of time
        if any(s.last_success_at for s in digest.sources if s.name.startswith(rule["publisher"])):
            checked.add(driver)
        for e in digest.new + digest.revised:
            if e.publisher != rule["publisher"] or not e.confirmed_official:
                continue
            text = _text(conn, e)
            if not rule["is_decision"].search(e.title):
                continue
            hits = [d for d, rx in rule["words"].items() if rx.search(text)]
            if len(hits) != 1:
                gaps.append(f"{e.evidence_id}: looks like a policy decision but the decision could not be read "
                            f"reliably ({'none' if not hits else ' and '.join(hits)} matched) - check the source")
                continue
            signals.append(DriverSignal(
                signal_id=f"AUTO-EV-{e.event_id:06d}", version=e.version_no, driver=driver,
                observed_at=e.version_observed_at, source_type="official", evidence_ids=[e.evidence_id],
                description=f"Decision read from the release text by keyword rule: {hits[0]}",
                decision=hits[0], surprise="unknown",
            ))
    return Extraction(signals, sorted(checked), gaps)
