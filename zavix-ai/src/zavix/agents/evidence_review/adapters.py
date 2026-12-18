"""Turn other agents' outputs into claims and evidence the reviewer can check.

The adapters copy what each agent SAID; the registry independently looks up what
the evidence SAYS. That separation is the point of a reviewer.
"""

from __future__ import annotations

from zavix.core.timeutil import fmt_ist, to_utc_iso

from zavix.agents.event_intel import AGENT_NAME as A01
from zavix.agents.event_intel.digest import Digest
from zavix.agents.india_impact import AGENT_NAME as A02
from zavix.agents.india_impact.models import ImpactReport, Scenario

from .models import Claim, Evidence


def claims_from_digest(d: Digest) -> list[Claim]:
    as_of = to_utc_iso(d.as_of)
    out = []
    for e in d.new + d.revised:
        when = f" at {fmt_ist(e.published_at)}" if e.published_at and "time_of_day_unknown" not in e.flags else ""
        out.append(Claim(claim_id=f"A01:{e.evidence_id}", produced_by=A01, kind="fact",
                         text=f'{e.publisher} published "{e.title}"{when}', evidence_ids=[e.evidence_id],
                         as_of=as_of))
    return out


def evidence_from_scenario(s: Scenario) -> list[Evidence]:
    """The observations behind Agent 02's signals: stated values, period and source type."""
    out = []
    for sig in s.signals:
        values = [v for v in (sig.previous_value, sig.current_value) if v is not None]
        text = " ".join(x for x in (sig.description, sig.period or "") if x)
        kind = "market_data" if sig.source_type == "market_data" else sig.source_type
        for eid in sig.evidence_ids:
            out.append(Evidence(evidence_id=eid, source_kind=kind, observed_at=sig.observed_at, text=text,
                                values=values, root=eid, mode=s.mode, self_reported=s.mode == "MANUAL"))
    return out


def claims_from_impact(r: ImpactReport) -> list[Claim]:
    out = []
    for n in r.notes:
        sid = f"A02:{n.signal.signal_id}/v{n.signal.version}"
        # The factual part of the headline; the rule map's own threshold note is configuration, not a claim.
        text = n.headline.split(" Below the ")[0]
        out.append(Claim(claim_id=f"{sid}:fact", produced_by=A02, kind="fact", text=text,
                         evidence_ids=n.signal.evidence_ids, as_of=r.as_of_utc))
        for e in n.effects:
            out.append(Claim(claim_id=f"{sid}:{e.sector}", produced_by=A02, kind="inferred_effect",
                             text=f"{e.label}: {e.direction} for operating earnings ({e.mechanism})",
                             evidence_ids=n.signal.evidence_ids, as_of=r.as_of_utc,
                             subject=f"{n.signal.driver}|{e.sector}", direction=e.direction.value))
    return out
