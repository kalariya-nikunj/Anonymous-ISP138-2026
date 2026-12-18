"""The briefing as one Markdown page. Content depends only on the inputs and the as-of time."""

from __future__ import annotations

from zavix.core.money import format_inr
from zavix.core.timeutil import fmt_ist

from zavix.agents.evidence_review.models import Verdict

from .pipeline import Briefing

MARK = {Verdict.RELEASE: "✅", Verdict.QUALIFY: "⚠"}
ICON = {"tailwind": "▲ tailwind", "headwind": "▼ headwind", "mixed": "◆ mixed", "unclear": "? unclear"}


def _qualifiers(b: Briefing, claim_id: str) -> str:
    r = b.reviews.get(claim_id)
    if r is None or r.verdict != Verdict.QUALIFY:
        return ""
    return " - _" + "; ".join(f.message for f in r.findings) + "_"


SPECIALIST_SECTIONS = [
    (("A05:", "A05F:"), "Company results and funds (Agent 05)", "No reviewed company or fund notes."),
    (("A06:",), "Chart notes (Agent 06)", "No reviewed chart notes."),
    (("A07:",), "IPOs (Agent 07)", "No reviewed IPO notes."),
]


def _has_input(b: Briefing, prefix: str) -> bool:
    return {"A05:": b.fundamentals is not None, "A06:": bool(b.technical), "A07:": bool(b.ipos)}[prefix]


def _in_focus(b: Briefing, gap: str, fundamentals) -> bool:
    """Company gaps only for held/watched companies; fund gaps always (funds are listed in full)."""
    if b.focus is None:
        return True
    names = {c.company.name for c in fundamentals.companies if c.company.instrument_id not in b.focus}
    return not any(gap.startswith(n) for n in names)


def render(b: Briefing) -> str:
    counts = b.run_record["counts"]
    held_back = counts["claims_withhold"] + counts["claims_reject"]
    L = [f"# Zavix AI · Morning briefing · {fmt_ist(b.inputs.as_of)}", "",
         f"**Data modes:** {', '.join(sorted(b.modes)) or 'none'}  ·  **Reviewed by Agent 04:** "
         f"{counts['claims_release']} released, {counts['claims_qualify']} qualified, {held_back} held back", ""]
    if "FIXTURE" in b.modes or "SYNTHETIC" in b.modes:
        L += ["> **Contains FIXTURE/SYNTHETIC data - test material, not real events, prices or holdings.**", ""]
    if b.risk:
        L += ["> PRIVATE - includes your holdings. Stays on this computer.", ""]
    L += ["> What changed, why it may matter, what is uncertain, where to verify. No forecasts, no "
          "recommendations, not advice. ✅ = released by the reviewer, ⚠ = shown with the reviewer's warning.", ""]

    n_sec = iter(range(1, 20))

    def h(title: str) -> list[str]:
        return [f"## {next(n_sec)}. {title}", ""]

    # ------------------------------------------------------------------ what changed
    L += h("What changed overnight")
    shown = 0
    for e in b.digest.new + b.digest.revised:
        v = b.verdict(f"A01:{e.evidence_id}")
        if v is None or v > Verdict.QUALIFY:
            continue
        shown += 1
        when = fmt_ist(e.published_at) if e.published_at else "time unknown"
        rev = f" · **revised** (v{e.version_no})" if e.previous else ""
        L.append(f"- {MARK[v]} **{e.title}** - {e.publisher}, {when}{rev} · [source]({e.link})"
                 f"{_qualifiers(b, f'A01:{e.evidence_id}')}")
    if not shown:
        L.append("- Nothing new from the monitored sources.")
    if b.digest.backlog:
        L.append(f"- _{len(b.digest.backlog)} older release(s) were collected for the first time (not overnight news)._")
    L.append("")

    # ------------------------------------------------------------------ drivers
    L += h("Driver changes")
    if not b.impact.notes:
        L.append("- No driver changes recorded.")
    for n in b.impact.notes:
        cid = f"A02:{n.signal.signal_id}/v{n.signal.version}:fact"
        v = b.verdict(cid)
        if v is None or v > Verdict.QUALIFY:
            continue
        how = " _(decision read from the release by keyword rule; surprise unknown)_" \
            if n.signal.signal_id.startswith("AUTO-") else ""
        L.append(f"- {MARK[v]} {n.headline}{how}{_qualifiers(b, cid)}")
    L.append("")

    # ------------------------------------------------------------------ why it matters
    L += h("Why it may matter to your holdings")
    if b.risk is None:
        L += ["- No portfolio supplied for this briefing.", ""]
    elif not b.risk.impact:
        L += ["- No reviewed sector note matches a holding or watched stock.", ""]
    else:
        L += ["_Untested hypotheses from Agent 02's rule map, passed by the reviewer with a warning. Watched stocks "
              "carry no weight._", "",
              "| Driver | Sector | Direction | Your holdings (weight) | Watched only |", "|---|---|---|---|---|"]
        for m in b.risk.impact:
            held = ", ".join(f"{n} ({w}%)" if w is not None else f"{n} (unpriced)" for n, w in m.held) or "-"
            L.append(f"| {m.driver} | {m.sector_label} | {ICON[m.direction]} | {held} | {', '.join(m.watched) or '-'} |")
        L.append("")
        if b.risk.unmatched_unknown:
            L += [f"- Not checked (sector unknown): {', '.join(b.risk.unmatched_unknown)}", ""]

    # 4 ------------------------------------------------------------------ portfolio
    if b.risk:
        r = b.risk
        pnl = ("+" if r.pnl_paise > 0 else "") + format_inr(r.pnl_paise)
        L += h("Portfolio snapshot") + [
              f"- **{r.book_name}**: priced value {format_inr(r.total_value_paise)} "
              f"({r.priced} of {len(r.holdings)} holdings priced, prices {r.price_mode})",
              f"- Unrealised P&L {pnl} on {r.pnl_count} of {len(r.holdings)} holdings; the rest unknown",
              f"- Risk profile '{r.profile.name}': " + ("within limits" if not r.breaches else
                                                       f"{len(r.breaches)} warning(s)")]
        L += [f"  - ⚠ {x}" for x in r.breaches]
        L.append("")

    # ------------------------------------------------------------------ specialists (Agents 05-07)
    for prefixes, title, empty in SPECIALIST_SECTIONS:
        if not _has_input(b, prefixes[0]):
            continue
        L += h(title)
        rows = [r for p in prefixes for r in b.shown(p)]
        for r in rows:
            L.append(f"- {MARK[r.verdict]} {r.claim.text}{_qualifiers(b, r.claim.claim_id)}")
        if not rows:
            L.append(f"- {empty}")
        if prefixes[0] == "A07:":
            gm = sum(v.grey_market_quotes for v in b.ipos)
            if gm:
                L.append(f"- 🚫 {gm} unverified grey-market quote(s) exist; they are not shown and not used.")
        L.append("")

    # ------------------------------------------------------------------ uncertain
    L += h("What is uncertain")
    uncertain: list[str] = []
    uncertain += [f"Contradiction: {c}" for c in b.contradictions]
    uncertain += b.extraction.gaps
    uncertain += b.digest.gaps
    uncertain += b.impact.gaps
    if b.risk:
        uncertain += b.risk.gaps
    if b.fundamentals:
        uncertain += [g for g in b.fundamentals.gaps if _in_focus(b, g, b.fundamentals)]
    uncertain += [g for v in b.technical if b.focus is None or v.instrument.instrument_id in b.focus for g in v.gaps]
    uncertain += [g for v in b.ipos for g in v.gaps]
    seen: set[str] = set()
    for u in uncertain:
        if u not in seen:
            seen.add(u)
            L.append(f"- {u}")
    if not seen:
        L.append("- No known gaps.")
    L.append("")

    # ------------------------------------------------------------------ verify
    L += h("Where to verify")
    checks: dict[str, list[str]] = {}
    matched = {m.sector for m in b.risk.impact} if b.risk else set()
    for n in b.impact.analysed:
        for e in n.effects:
            if e.sector in matched:
                checks.setdefault(e.label, []).extend(x for x in e.confirm_with if x not in checks.get(e.label, []))
    for label, items in checks.items():
        L.append(f"- **{label}:** {'; '.join(items)}")
    L.append("- Every release above links to its source; open it before acting on anything.")
    L.append("")

    # ------------------------------------------------------------------ held back
    L += h("Held back by the reviewer")
    blocked = [r for r in b.reviews.values() if r.verdict >= Verdict.WITHHOLD]
    if not blocked:
        L.append("- Nothing was held back.")
    for r in blocked:
        L.append(f"- **{r.verdict.word}** · {r.claim.text} - " + "; ".join(f.message for f in r.findings))
    L += ["", f"_Briefing v{b.run_record['briefing_version']} · agents: " +
          ", ".join(f"{k} v{v}" for k, v in b.run_record["agents"].items() if v) +
          f" · rule map v{b.run_record['rule_map_version']}. Only information known by {fmt_ist(b.inputs.as_of)} "
          "was used._", ""]
    return "\n".join(L)
