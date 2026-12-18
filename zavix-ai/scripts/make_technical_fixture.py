"""Generate fixtures/technical/bars.json - SYNTHETIC daily bars for Agent 06 tests.

Deterministic: the noise comes from fixed seeds, so running it again produces exactly the same file.
Run:  .\\.venv\\Scripts\\python scripts\\make_technical_fixture.py

Built-in test cases:
- ZX-PAINTS    gentle downtrend; an INCOMPLETE bar for 18 Dec (session still trading)
- ZX-UPSTREAM  uptrend; last complete day closes at the 10% upper circuit on 3.5x volume;
               one bad bar (high below close) and one corrected (duplicate) bar
- ZX-SPLITCO   1:5 split on 15 Oct 2026 (recorded) - raw price falls ~80% but nothing happened
- ZX-TROUBLED  -78% in one day with NO corporate action - a collapse (or a missing record)
- ZX-MISSINGCA exactly -50% with no recorded action - looks like a 1:2 split, must be checked
"""

from __future__ import annotations

import json
import math
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "fixtures" / "technical" / "bars.json"
START, END = date(2025, 10, 20), date(2026, 12, 17)


def tick(x: float) -> str:
    return f"{round(x * 20) / 20:.2f}"  # NSE-style 0.05 tick


def up_tick(x: float) -> float:
    return math.ceil(x * 20 - 1e-9) / 20


def down_tick(x: float) -> float:
    return math.floor(x * 20 + 1e-9) / 20


def sessions() -> list[date]:
    d, out = START, []
    while d <= END:
        if d.weekday() < 5:  # weekdays only: no exchange holiday calendar yet
            out.append(d)
        d += timedelta(days=1)
    return out


def received(d: date) -> str:
    return f"{d.isoformat()}T10:30:00Z"  # 16:00 IST, after the close


def noisy(path: list[float], seed: int, daily: float = 0.012) -> list[float]:
    """Add day-to-day noise from a FIXED seed: realistic-looking, yet identical on every run."""
    rng = random.Random(seed)
    return [p * (1 + rng.gauss(0, daily)) for p in path]


def bars_for(iid: str, closes: list[float], days: list[date], volumes: list[int], seed: int) -> list[dict]:
    rng = random.Random(seed + 1000)
    out, prev = [], closes[0]
    for i, (d, c) in enumerate(zip(days, closes)):
        # After a split or crash the market opens at the NEW level, so a big jump opens near today's close.
        ref = prev if abs(c / prev - 1) < 0.2 else c
        o = ref * (1 + rng.gauss(0, 0.006))
        hi = up_tick(max(o, c) * (1 + abs(rng.gauss(0, 0.007))))
        lo = down_tick(min(o, c) * (1 - abs(rng.gauss(0, 0.007))))
        out.append({"instrument_id": iid, "session_date": d.isoformat(), "open": tick(o), "high": f"{hi:.2f}",
                    "low": f"{lo:.2f}", "close": tick(c), "volume": volumes[i], "received_at": received(d)})
        prev = c
    return out


def main() -> None:
    days = sessions()
    n = len(days)
    idx = range(n)
    vrng = random.Random(7)
    base_vol = [int(100000 * (1 + 0.25 * math.sin(i / 3)) * (0.8 + 0.4 * vrng.random())) for i in idx]
    bars: list[dict] = []

    paints = noisy([2700 - 1.3 * i + 40 * math.sin(i / 11) for i in idx], 1)
    bars += bars_for("ZX-PAINTS", paints, days, base_vol, 1)
    bars.append({"instrument_id": "ZX-PAINTS", "session_date": "2026-12-18", "open": "2300.00", "high": "2330.00",
                 "low": "2150.00", "close": "2160.00", "volume": 40000, "complete": False,
                 "received_at": "2026-12-18T06:00:00Z"})

    upstream = noisy([250 + 0.28 * i + 8 * math.sin(i / 7) for i in idx], 2)
    upstream[-1] = round(upstream[-2] * 20) / 20 * 1.10  # +10% on the last complete day
    vols = list(base_vol)
    vols[-1] = int(sum(vols[-21:-1]) / 20 * 3.5)
    up_bars = bars_for("ZX-UPSTREAM", upstream, days, vols, 2)
    up_bars[-1]["high"] = up_bars[-1]["close"]  # closed at the upper circuit
    bad = next(b for b in up_bars if b["session_date"] == "2026-06-10")
    bad["high"] = tick(float(bad["close"]) - 5)  # invalid: high below close
    dup = dict(next(b for b in up_bars if b["session_date"] == "2026-07-01"))
    dup["received_at"] = "2026-07-02T04:00:00Z"
    dup["close"] = tick(float(dup["close"]) + 0.5)
    dup["high"] = f"{max(float(dup['high']), float(dup['close'])):.2f}"
    bars += up_bars + [dup]

    ex = date(2026, 10, 15)
    split_path = noisy([600 + 0.5 * i + 15 * math.sin(i / 8) for i in idx], 3)
    split = [p / (5 if days[i] >= ex else 1) for i, p in enumerate(split_path)]
    bars += bars_for("ZX-SPLITCO", split, days, [v * (5 if days[i] >= ex else 1) for i, v in enumerate(base_vol)], 3)

    crash = date(2026, 11, 20)
    troubled = [p * (0.22 if days[i] >= crash else 1)
                for i, p in enumerate(noisy([400 + 10 * math.sin(i / 10) for i in idx], 4))]
    bars += bars_for("ZX-TROUBLED", troubled, days,
                     [v * (4 if days[i] == crash else 1) for i, v in enumerate(base_vol)], 4)

    halve = date(2026, 11, 5)
    missing = [p * (0.5 if days[i] >= halve else 1) for i, p in enumerate(noisy([900 + 0.2 * i for i in idx], 5))]
    for i, d in enumerate(days):  # make the halving exact on the ex-day
        if d == halve:
            missing[i] = round(missing[i - 1] * 20) / 20 / 2
    bars += bars_for("ZX-MISSINGCA", missing, days, base_vol, 5)

    data = {
        "mode": "SYNTHETIC",
        "description": "Generated by scripts/make_technical_fixture.py. Fictional daily bars, not market data.",
        "instruments": [
            {"instrument_id": "ZX-PAINTS", "name": "Zavix Example Paints Ltd (FICTIONAL)", "price_band_pct": "20"},
            {"instrument_id": "ZX-UPSTREAM", "name": "Zavix Example Upstream Ltd (FICTIONAL)", "price_band_pct": "10"},
            {"instrument_id": "ZX-SPLITCO", "name": "Zavix Example Splitco Ltd (FICTIONAL)", "price_band_pct": "20"},
            {"instrument_id": "ZX-TROUBLED", "name": "Zavix Example Troubled Ltd (FICTIONAL)", "price_band_pct": None},
            {"instrument_id": "ZX-MISSINGCA", "name": "Zavix Example Halfco Ltd (FICTIONAL)", "price_band_pct": None},
        ],
        "actions": [
            {"instrument_id": "ZX-SPLITCO", "kind": "split", "ex_date": ex.isoformat(), "shares_before": 1,
             "shares_after": 5, "announced_at": "2026-09-20T10:00:00Z", "source": "synthetic record date notice"},
        ],
        "bars": bars,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"wrote {len(bars)} bars to {OUT}")


if __name__ == "__main__":
    main()
