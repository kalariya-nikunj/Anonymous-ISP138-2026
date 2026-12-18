"""Turn driver signals into sector notes using the rule map. Deterministic: same input, same output."""

from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from zavix.core.timeutil import parse_utc_iso, to_utc_iso

from .models import Direction, DriverNote, DriverRule, DriverSignal, ImpactReport, Scenario, SectorEffect, TransmissionMap

TWO_DP = Decimal("0.01")


def known_signals(signals: list[DriverSignal], as_of: datetime) -> list[tuple[DriverSignal, list[int]]]:
    """Latest version of each signal known at as_of, plus the version numbers it replaced.
    Anything observed after as_of is invisible (no future information)."""
    by_id: dict[str, list[DriverSignal]] = {}
    for s in signals:
        if parse_utc_iso(s.observed_at) <= as_of:
            by_id.setdefault(s.signal_id, []).append(s)
    out = []
    for versions in by_id.values():
        versions.sort(key=lambda s: s.version)
        out.append((versions[-1], [v.version for v in versions[:-1]]))
    return sorted(out, key=lambda x: parse_utc_iso(x[0].observed_at))


def pct_change(previous: Decimal, current: Decimal) -> Decimal:
    return ((current - previous) / previous * 100).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _effects(rule: DriverRule, up: bool, force_unclear: str | None = None) -> list[SectorEffect]:
    out = []
    for e in rule.effects:
        direction = e.direction(up)
        conditions = list(e.conditions)
        if force_unclear:
            direction = Direction.UNCLEAR
            conditions = [force_unclear] + conditions
        out.append(SectorEffect(sector=e.sector, label=e.label, role=e.role, direction=direction,
                                mechanism=e.mechanism, conditions=conditions, confirm_with=e.confirm_with))
    return out


def analyse_signal(signal: DriverSignal, replaced: list[int], tmap: TransmissionMap) -> DriverNote:
    rule = tmap.drivers.get(signal.driver)
    base = dict(signal=signal, replaced_versions=replaced)
    if rule is None:
        return DriverNote(**base, driver_label=signal.driver, status="unknown_driver",
                          headline=f"No transmission rules for driver '{signal.driver}'; not analysed.",
                          missing=[f"rule map has no entry for '{signal.driver}'"])

    missing = [f"no {d} available" for d in rule.needs_data if d not in signal.available_data]
    common = dict(**base, driver_label=rule.label, channels=rule.channels,
                  competing_explanations=rule.competing_explanations)

    if signal.source_type == "media":
        return DriverNote(**common, status="withheld_unconfirmed",
                          headline=f"Unconfirmed media report ({rule.label}): sector notes withheld "
                                   "until an official source or market data confirms it.",
                          missing=["official confirmation of the reported event"] + missing)

    if rule.kind == "level":
        if signal.previous_value is None or signal.current_value is None or signal.previous_value <= 0:
            return DriverNote(**common, status="invalid",
                              headline="Signal lacks valid previous and current values; not analysed.",
                              missing=["previous and current values"] + missing)
        pct = pct_change(signal.previous_value, signal.current_value)
        up = pct > 0
        move = "up" if pct > 0 else ("down" if pct < 0 else "none")
        word = rule.up_word if up else rule.down_word
        period = f" over {signal.period}" if signal.period else ""
        headline = (f"{rule.label} {word} {abs(pct)}%{period} "
                    f"({signal.previous_value} → {signal.current_value} {rule.unit}).")
        if abs(pct) < rule.material_change_pct:
            return DriverNote(**common, status="below_threshold", change_pct=pct, move=move,
                              headline=headline + f" Below the {rule.material_change_pct}% materiality "
                                                  "threshold: no sector notes.", missing=missing)
        return DriverNote(**common, status="analysed", change_pct=pct, move=move, headline=headline,
                          effects=_effects(rule, up), missing=missing)

    # policy driver
    if signal.decision is None:
        return DriverNote(**common, status="invalid", headline="Policy signal has no decision; not analysed.",
                          missing=["the decision (hike, hold or cut)"] + missing)
    surprise = signal.surprise
    if surprise != "unknown" and not signal.consensus_evidence_id:
        missing.insert(0, f"surprise was labelled '{surprise}' without a timestamped consensus forecast - ignored")
        surprise = "unknown"
    headline = f"{rule.label}: {signal.decision}."
    if surprise == "in_line":
        return DriverNote(**common, status="in_line", headline=headline + " In line with the recorded "
                          "consensus: little new information, so no sector notes.", missing=missing)
    if surprise == "unknown":
        missing.insert(0, "no timestamped consensus forecast, so the surprise is unknown")
        return DriverNote(**common, status="analysed", move="none",
                          headline=headline + " Surprise unknown: sectors listed, direction unclear.",
                          effects=_effects(rule, True, force_unclear="Direction depends on whether the "
                                           "decision was tighter or looser than expected, which is unknown"),
                          missing=missing)
    up = surprise == "hawkish"
    return DriverNote(**common, status="analysed", move="up" if up else "down",
                      headline=headline + f" Recorded as a {rule.up_word if up else rule.down_word}.",
                      effects=_effects(rule, up), missing=missing)


def analyse(scenario: Scenario, tmap: TransmissionMap, as_of: datetime | None = None) -> ImpactReport:
    as_of = as_of or parse_utc_iso(scenario.default_as_of)
    known = known_signals(scenario.signals, as_of)
    notes = [analyse_signal(s, replaced, tmap) for s, replaced in known]

    seen = {n.signal.driver for n in notes} | set(scenario.checked_drivers)
    gaps = [f"{tmap.drivers[d].label}: not checked - effects unknown" for d in tmap.drivers if d not in seen]
    for n in notes:
        gaps += [f"{n.driver_label}: {m}" for m in n.missing]
    return ImpactReport(as_of_utc=to_utc_iso(as_of), mode=scenario.mode, map_version=tmap.version,
                        map_status=tmap.status, notes=notes, gaps=gaps)
