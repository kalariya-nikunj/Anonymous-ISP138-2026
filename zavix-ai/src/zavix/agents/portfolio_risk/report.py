"""Render Agent 03's report. Contains PRIVATE amounts: write it only under data/ (git-ignored)."""

from __future__ import annotations

from datetime import timedelta

from zavix.core.contracts import AgentResult, AgentStatus, DataMode
from zavix.core.money import format_inr
from zavix.core.timeutil import IST, fmt_ist, to_utc_iso

from . import AGENT_NAME, AGENT_VERSION
from .analyse import UNKNOWN, RiskReport

ICON = {"tailwind": "▲ tailwind", "headwind": "▼ headwind", "mixed": "◆ mixed", "unclear": "? unclear"}


def _inr(p: int | None) -> str:
    return format_inr(p) if p is not None else "unknown"


def _signed(p: int | None) -> str:
    if p is None:
        return "unknown"
    return ("+" if p > 0 else "") + format_inr(p)


def _held_for(v, day) -> str:
    if v.first_acquired is None:
        return "unknown (no purchase date)"
    oldest = (day - v.first_acquired).days
    if v.last_acquired == v.first_acquired and not v.undated_lots:
        return f"{oldest} days"
    newest = (day - v.last_acquired).days
    extra = f" + {v.undated_lots} undated lot(s)" if v.undated_lots else ""
    return f"{newest}-{oldest} days{extra}"


def render_markdown(r: RiskReport) -> str:
    day = r.as_of.astimezone(IST).date()
    L = [
        "# Zavix AI · Portfolio & Risk",
        "",
        f"**Book:** {r.book_name} ({r.book_kind})  ·  **As of:** {fmt_ist(r.as_of)}  ·  "
        f"**Prices:** {r.price_mode}  ·  **Risk profile:** {r.profile.name} - {r.profile.description}",
        "",
        "> PRIVATE - this report contains your amounts. It stays on this computer.",
    ]
    if r.price_mode == "SYNTHETIC":
        L.append("> **SYNTHETIC prices for fictional companies - not market data.**")
    L += ["> All figures are computed from your records and the price file. No forecasts, no recommendations.", ""]

    L += ["## 1. Summary", ""]
    L.append(f"- **Value of priced holdings:** {_inr(r.total_value_paise)} "
             f"({r.priced} of {len(r.holdings)} holdings priced)")
    L.append(f"- **Unrealised profit/loss:** {_signed(r.pnl_paise)} on {r.pnl_count} of {len(r.holdings)} holdings "
             f"(cost {_inr(r.cost_complete_paise)}); the rest is unknown")
    L.append(f"- **Watchlist:** {len(r.watchlist)} item(s), shown for context only - no weight in any total")
    L.append("")

    L += ["## 2. Holdings", "",
          "| Holding | Sector | Qty | Price (date) | Value | Weight | Cost incl. fees | P&L | Held for |",
          "|---|---|---|---|---|---|---|---|---|"]
    for v in r.holdings:
        h = v.holding
        price = (f"₹{v.price.price} ({v.price.as_of}{', STALE' if v.stale else ''})" if v.price else "none")
        cost = _inr(h.cost_paise + h.fees_paise) + ("" if h.basis_complete else " (incomplete)")
        weight = f"{v.weight_pct}%" if v.weight_pct is not None else "-"
        L.append(f"| {h.name} | {v.sector} | {h.quantity} | {price} | {_inr(v.value_paise)} | {weight} | {cost} | "
                 f"{_signed(v.pnl_paise)} | {_held_for(v, day)} |")
    L += ["", "_Holding period is shown for reference only; tax treatment is not computed yet._", ""]

    L += ["## 3. Concentration", "", "| Sector | Weight |", "|---|---|"]
    for s, w in r.sector_weights.items():
        L.append(f"| {'Unknown (incl. funds without look-through)' if s == UNKNOWN else s} | {w}% |")
    L += ["", f"**Against the '{r.profile.name}' profile:**", ""]
    L += [f"- ⚠ {b}" for b in r.breaches] or ["- within all limits"]
    L.append("")

    if r.impact_mode is not None:
        L += ["## 4. Today's sector notes (from Agent 02) matched to this book", "",
              "_Hypotheses from Agent 02's rule map, not forecasts. Watched items carry no weight._", ""]
        if not r.impact:
            L += ["- No sector note matched a holding or watched item.", ""]
        else:
            L += ["| Driver | Sector | Direction | Your holdings (weight) | Watched only |", "|---|---|---|---|---|"]
            for m in r.impact:
                held = ", ".join(f"{n} ({w}%)" if w is not None else f"{n} (unpriced)" for n, w in m.held) or "-"
                L.append(f"| {m.driver} | {m.sector_label} | {ICON[m.direction]} | {held} | "
                         f"{', '.join(m.watched) or '-'} |")
            L.append("")
        if r.unmatched_unknown:
            L += ["**Could not be checked (sector unknown):** " + ", ".join(r.unmatched_unknown), ""]

    if r.scenarios:
        labels = [f"{a:+}%" for a in r.scenario_assumptions]
        L += ["## 5. Sell now vs hold six months - YOUR assumptions", "",
              "_These are your own what-if price changes, not forecasts. Fees, taxes and dividends are not included._",
              "", "| Holding | Sell now (gross) | " + " | ".join(f"Hold, price {x}" for x in labels) + " |",
              "|---|---|" + "---|" * len(labels)]
        for s in r.scenarios:
            L.append(f"| {s.name} | {_inr(s.sell_now_paise)} | " +
                     " | ".join(f"{_inr(s.outcomes[x])} ({_signed(s.outcomes[x] - s.sell_now_paise)})"
                                for x in labels) + " |")
        L.append("")

    L += ["## Gaps", ""] + ([f"- {g}" for g in r.gaps] or ["- none"])
    L += ["", f"_Generated by Agent {AGENT_NAME} v{AGENT_VERSION}. Prices dated after {day} were ignored._", ""]
    return "\n".join(L)


def to_agent_result(r: RiskReport) -> AgentResult:
    facts = [f"Value of priced holdings {_inr(r.total_value_paise)} ({r.priced} of {len(r.holdings)} priced)",
             f"Unrealised P&L {_signed(r.pnl_paise)} on {r.pnl_count} of {len(r.holdings)} holdings"]
    facts += [f"{v.holding.name}: weight {v.weight_pct}%" for v in r.holdings if v.weight_pct is not None]
    facts += [f"Concentration: {b}" for b in r.breaches]
    inferred = [f"Hypothesis from Agent 02: {m.sector_label} {m.direction} ({m.driver}); held: "
                f"{', '.join(n for n, _ in m.held) or 'none'}; watched only: {', '.join(m.watched) or 'none'}"
                for m in r.impact]
    modes = [DataMode(r.price_mode)] + ([DataMode(r.impact_mode)] if r.impact_mode else [])
    return AgentResult(
        agent=AGENT_NAME, agent_version=AGENT_VERSION, as_of_utc=to_utc_iso(r.as_of),
        data_modes=sorted(set(modes)),
        summary=f"{r.priced}/{len(r.holdings)} holdings priced; {len(r.breaches)} concentration warning(s); "
                f"{len(r.impact)} sector note match(es); {len(r.gaps)} gap(s).",
        facts=facts, inferred_effects=inferred, missing_information=r.gaps,
        valid_until_utc=to_utc_iso(r.as_of + timedelta(hours=24)),
        status=AgentStatus.PARTIAL if r.gaps else AgentStatus.OK,
    )
