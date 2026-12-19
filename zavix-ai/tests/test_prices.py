"""Tej HQ end-of-day prices: client safety, exact numbers, sync with fallback, export to the other agents.
All responses here are MADE UP in Tej HQ's documented format (its terms forbid publishing real data)."""

from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal

import pytest

from zavix.agents.portfolio_risk.inputs import load_prices
from zavix.agents.technical.analyse import analyse_instrument
from zavix.agents.technical.models import load_file as load_bars
from zavix.agents.technical.models import load_settings
from zavix.core.timeutil import IST
from zavix.paper import engine as E
from zavix.paper.rules import load_config
from zavix.prices import store
from zavix.prices.tejhq import BASE, Client, TejError, http_get

TODAY = date(2026, 12, 19)


def day(d, o, h, l, c, v=1000):
    return {"date": d, "open": o, "high": h, "low": l, "close": c, "last": c, "prev_close": o, "volume": v,
            "turnover": 1.0, "trades": 10}


def made_up_ohlcv(rows):  # numbers written as JSON decimals, exactly like the API
    return json.dumps({"data": rows, "meta": {"exchange": "NSE", "symbol": "TESTCO", "count": len(rows)}}).encode()


ROWS = [day("2026-12-16", 100.10, 102.55, 99.80, 101.20), day("2026-12-17", 101.20, 104.00, 100.95, 103.45),
        day("2026-12-18", 103.40, 103.90, 101.10, 101.65)]
ACTIONS = {"data": [
    {"exchange": "NSE", "symbol": "TESTCO", "isin": "ZZTEST", "company": "Test Co (MADE UP)", "ex_date": "2026-12-17",
     "type": "split", "face_value_from": 10, "face_value_to": 2, "raw_subject": "Split from Rs 10 to Rs 2 (made up)"},
    {"exchange": "NSE", "symbol": "TESTCO", "isin": "ZZTEST", "company": "Test Co (MADE UP)", "ex_date": "2026-12-18",
     "type": "bonus", "ratio_num": 1, "ratio_den": 2, "raw_subject": "Bonus 1:2 (made up)"},
    {"exchange": "NSE", "symbol": "TESTCO", "isin": "ZZTEST", "company": "Test Co (MADE UP)", "ex_date": "2026-12-18",
     "type": "split", "raw_subject": "Split (details missing, made up)"},
    {"exchange": "NSE", "symbol": "TESTCO", "isin": "ZZTEST", "company": "Test Co (MADE UP)", "ex_date": "2017-09-07",
     "type": "bonus", "ratio_num": 1, "ratio_den": 1, "raw_subject": "Old bonus before the history (made up)"},
    {"exchange": "NSE", "symbol": "TESTCO", "isin": "ZZTEST", "company": "Test Co (MADE UP)", "ex_date": "2026-10-01",
     "type": "dividend", "cash_amount": 5, "raw_subject": "Dividend Rs 5 (made up)"},
]}


class Fake:
    """Answers like Tej HQ; records every URL asked for. Never touches the network."""

    def __init__(self, rows=ROWS, actions=ACTIONS, fail=None):
        self.rows, self.actions, self.fail, self.urls = rows, actions, fail, []

    def __call__(self, url):
        self.urls.append(url)
        if self.fail:
            raise TejError(self.fail)
        if "/v1/actions/" in url:
            return json.dumps(self.actions).encode()
        return made_up_ohlcv(self.rows)


def client(fake):
    waits = []
    c = Client(fetcher=fake, sleeper=waits.append, clock=lambda: 0.0)
    c.waits = waits
    return c


# ---------------------------------------------------------------- client

def test_prices_are_exact_decimals_not_floats():
    rows = client(Fake()).ohlcv("NSE", "TESTCO", date(2026, 12, 1), TODAY)
    assert rows[0].close == Decimal("101.20") and isinstance(rows[0].close, Decimal)
    assert rows[1].open == Decimal("101.20")


def test_requests_go_only_to_the_documented_keyless_endpoints():
    fake = Fake()
    c = client(fake)
    c.ohlcv("nse", "testco", date(2026, 12, 1), TODAY)
    c.actions("TESTCO")
    assert fake.urls == [f"{BASE}/v1/ohlcv/nse/TESTCO?from=2026-12-01&to=2026-12-19", f"{BASE}/v1/actions/TESTCO"]


def test_calls_are_spaced_to_respect_the_rate_limit():
    c = client(Fake())
    for _ in range(3):
        c.actions("TESTCO")
    assert c.waits == [pytest.approx(2.1), pytest.approx(2.1)]  # 5 requests per 10 seconds, with margin


@pytest.mark.parametrize("symbol", ["", "RELIANCE;DROP", "../etc", "A" * 31, "RELIANCE?x=1"])
def test_bad_symbols_are_refused_before_any_request(symbol):
    fake = Fake()
    with pytest.raises(TejError):
        client(fake).ohlcv("NSE", symbol, date(2026, 12, 1), TODAY)
    assert fake.urls == []


def test_only_the_tej_hq_host_over_https_is_allowed():
    for url in ("http://api.tejhq.dev/v1/status", "https://evil.example/v1/ohlcv/nse/X", "https://tejhq.dev.evil.example/"):
        with pytest.raises(TejError, match="only https://api.tejhq.dev"):
            http_get(url)


@pytest.mark.parametrize("body", [b"not json", b'{"rows": []}', b'{"data": {"x": 1}}'])
def test_unexpected_answers_are_errors_not_guesses(body):
    with pytest.raises(TejError):
        Client(fetcher=lambda url: body, sleeper=lambda s: None).actions("TESTCO")


# ---------------------------------------------------------------- sync and fallback

def test_first_sync_stores_history_and_actions(tmp_path):
    conn = store.connect(tmp_path / "m.db")
    fake = Fake()
    r = store.sync_symbol(conn, client(fake), "NSE", "TESTCO", TODAY)
    assert (r.status, r.new_days, r.last_date) == ("ok", 3, "2026-12-18")
    assert "from=2025-11-14" in fake.urls[0]  # about 400 days of history the first time
    assert conn.execute("SELECT COUNT(*) FROM corp_actions").fetchone()[0] == 5


def test_repeat_sync_adds_nothing_and_corrections_are_counted(tmp_path):
    conn = store.connect(tmp_path / "m.db")
    store.sync_symbol(conn, client(Fake()), "NSE", "TESTCO", TODAY)
    again = store.sync_symbol(conn, client(Fake()), "NSE", "TESTCO", TODAY)
    assert (again.new_days, again.revised_days) == (0, 0)
    corrected = ROWS[:2] + [day("2026-12-18", 103.40, 103.90, 101.10, 101.70)]
    fake = Fake(rows=corrected)
    fixed = store.sync_symbol(conn, client(fake), "NSE", "TESTCO", TODAY)
    assert fixed.revised_days == 1 and "from=2026-12-11" in fake.urls[0]  # re-reads the last week for corrections
    row = conn.execute("SELECT close, revisions FROM eod_bars WHERE date='2026-12-18'").fetchone()
    assert (row["close"], row["revisions"]) == ("101.70", 1)


def test_failure_keeps_stored_prices_and_is_reported(tmp_path):
    conn = store.connect(tmp_path / "m.db")
    store.sync_symbol(conn, client(Fake()), "NSE", "TESTCO", TODAY)
    r = store.sync_symbol(conn, client(Fake(fail="TimeoutError: timed out")), "NSE", "TESTCO", TODAY)
    assert r.status == "failed" and r.last_date == "2026-12-18"
    assert conn.execute("SELECT COUNT(*) FROM eod_bars").fetchone()[0] == 3
    s = store.status(conn, [("NSE", "TESTCO")], date(2026, 12, 28))[0]
    assert s["stale"] and s["last_status"] == "failed"


# ---------------------------------------------------------------- export to the other agents

@pytest.fixture
def exported(tmp_path):
    conn = store.connect(tmp_path / "m.db")
    store.sync_symbol(conn, client(Fake()), "NSE", "TESTCO", TODAY)
    return store.export(conn, {"NSE:TESTCO": ("NSE", "TESTCO", "Test Co (MADE UP)"),
                               "NSE:NODATA": ("NSE", "NODATA", "No data")}, tmp_path / "out")


def test_export_is_labelled_end_of_day_and_loads_in_the_other_agents(exported):
    prices = load_prices(exported.prices_file)
    bars = load_bars(exported.bars_file)
    assert prices.mode == bars.mode == "END OF DAY"
    assert prices.prices[0].price == Decimal("101.65") and prices.prices[0].as_of == date(2026, 12, 18)
    assert len(bars.bars) == 3 and all(b.complete for b in bars.bars)
    assert exported.missing == ["NSE:NODATA"]
    for f in (exported.prices_file, exported.bars_file):
        assert "LIVE" not in f.read_text(encoding="utf-8").upper().replace("NOT LIVE", "")


def test_splits_and_bonuses_are_converted_and_unclear_ones_flagged(exported):
    acts = {(a.kind, a.ex_date.isoformat()): a for a in load_bars(exported.bars_file).actions}
    assert (acts[("split", "2026-12-17")].shares_before, acts[("split", "2026-12-17")].shares_after) == (1, 5)
    assert (acts[("bonus", "2026-12-18")].shares_before, acts[("bonus", "2026-12-18")].shares_after) == (2, 3)
    assert len(acts) == 2 and any("details missing" in u for u in exported.unreadable_actions)
    assert ("bonus", "2017-09-07") not in acts  # before the stored history: changes nothing, so not exported


def test_charts_and_simulator_run_on_exported_end_of_day_bars(exported):
    data = load_bars(exported.bars_file)
    v = analyse_instrument(data, data.instruments[0], datetime.now(IST), load_settings())  # bars are stamped with the fetch time
    assert v.last_date == date(2026, 12, 18) and v.close is not None
    m = E.market_from(data)
    assert m.mode == "END OF DAY" and m.sessions == ["2026-12-16", "2026-12-17", "2026-12-18"]
    assert load_config()  # the simulator reads the same bars format
