"""Milestone 4: paper trading. The blueprint's checks: reconcile every balance, duplicate requests, gap stops,
simultaneous sells, blocked funds, clone isolation, resets and restored backups - plus each fill rule by hand."""

from __future__ import annotations

import sqlite3
from decimal import Decimal

import pytest

from tests.conftest import ROOT
from zavix.agents.technical import cli as technical_cli
from zavix.agents.technical.models import load_file as load_bars
from zavix.paper import cli
from zavix.paper import engine as E
from zavix.paper.rules import Bar, OrderView, fees, load_config, match, tick_down, tick_up
from zavix.portfolio import cli as portfolio_cli
from zavix.portfolio.store import connect, import_file

R = E.OrderRequest
SLIP, PART = 10, Decimal(10)


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def market():
    return E.market_from(load_bars(technical_cli.FIXTURE))


@pytest.fixture
def db(tmp_path, cfg):
    conn = connect(tmp_path / "p.db")
    E.init(conn)
    import_file(conn, portfolio_cli.load_file(portfolio_cli.SAMPLE), origin="test")
    E.ensure_paper_book(conn, "PAPER-1", cfg, "2026-09-28")
    yield conn
    conn.close()


def order(conn, oid):
    return conn.execute("SELECT * FROM orders WHERE order_id=?", (oid,)).fetchone()


def ok(conn, book="PAPER-1"):
    assert E.reconcile(conn, book) == []


# ---------------------------------------------------------------- fill rules, by hand

def bar(o, h, l, c, v=100_000, prev=None, band=None, d="2026-01-02"):
    return Bar(d, o, h, l, c, v, prev, Decimal(band) if band else None)


def test_market_orders_fill_at_the_open_with_slippage_rounded_against_you():
    b = bar(10_000, 10_500, 9_800, 10_200)
    buy = match(OrderView("buy", "market", 10), b, SLIP, PART)
    sell = match(OrderView("sell", "market", 10), b, SLIP, PART)
    assert buy.price == 10_010 and sell.price == 9_990  # ₹100.10 / ₹99.90
    assert tick_up(Decimal("10001")) == 10_005 and tick_down(Decimal("10004")) == 10_000


@pytest.mark.parametrize("o, l, expected_price, note", [
    (9_900, 9_800, 9_900, ""),         # opens below the limit -> the open
    (10_200, 9_900, 10_000, ""),       # trades through the limit -> the limit
    (10_200, 10_000, None, "touched"),  # only touched -> no fill (queue position unknown)
])
def test_limit_buy(o, l, expected_price, note):
    out = match(OrderView("buy", "limit", 10, limit=10_000), bar(o, 10_300, l, 10_100), SLIP, PART)
    assert out.price == expected_price and note in out.note


def test_stop_sell_triggering_is_not_filling_and_a_gap_gives_the_worse_open():
    stop = OrderView("sell", "stop", 10, trigger=9_000)
    no_gap = match(stop, bar(9_500, 9_600, 8_900, 9_100), SLIP, PART)
    gap = match(stop, bar(8_000, 8_200, 7_900, 8_100), SLIP, PART)
    quiet = match(stop, bar(9_500, 9_600, 9_100, 9_300), SLIP, PART)
    assert no_gap.triggered_now and no_gap.price == 8_990  # trigger less slippage
    assert gap.triggered_now and gap.price == 7_990 and "gapped below the stop" in gap.note
    assert not quiet.triggered_now and quiet.fill_qty == 0


def test_lower_circuit_lock_leaves_a_triggered_stop_unfilled_until_buyers_return():
    locked = bar(8_000, 8_000, 8_000, 8_000, prev=10_000, band="20")
    first = match(OrderView("sell", "stop", 10, trigger=9_000), locked, SLIP, PART)
    assert first.triggered_now and first.fill_qty == 0 and "lower circuit" in first.note
    later = match(OrderView("sell", "stop", 10, trigger=9_000, triggered=True), bar(7_600, 7_900, 7_400, 7_800), SLIP, PART)
    assert later.fill_qty == 10 and later.price == 7_590  # next open, as a market sell


def test_upper_circuit_lock_means_no_sellers_for_a_buy():
    out = match(OrderView("buy", "market", 10), bar(12_000, 12_000, 12_000, 12_000, prev=10_000, band="20"), SLIP, PART)
    assert out.fill_qty == 0 and "upper circuit" in out.note


def test_thin_volume_gives_a_partial_fill():
    out = match(OrderView("buy", "market", 500), bar(10_000, 10_100, 9_900, 10_000, v=2_000), SLIP, PART)
    assert out.fill_qty == 200 and "partial" in out.note


def test_trailing_stop_checks_the_old_trigger_before_raising_it():
    t = OrderView("sell", "trailing", 10, trail_pct=Decimal(5), trail_ref=10_000)
    first = match(t, bar(10_000, 11_000, 9_600, 10_900), SLIP, PART)  # old trigger 95.00 not hit; ref -> 110
    assert not first.triggered_now and first.trail_ref == 11_000
    t.trail_ref = first.trail_ref
    second = match(t, bar(10_800, 10_900, 10_400, 10_500), SLIP, PART)  # new trigger 104.50 hit
    assert second.triggered_now and second.fill_qty == 10


def test_fees_are_exact_paise(cfg):
    f = fees("buy", 100_000, cfg)  # ₹1,000 buy
    assert (f["stt"], f["exchange"], f["stamp"], f["gst"], f["total"]) == (100, 3, 15, 1, 119)
    assert fees("sell", 100_000, cfg)["stamp"] == 0


# ---------------------------------------------------------------- ledger rules

def test_unbalanced_entries_are_refused(db):
    with pytest.raises(E.PaperError, match="unbalanced"):
        E.post(db, "PAPER-1", "x", "bad", [("cash", "INR", 100)], None)


def test_reconcile_catches_tampering(db):
    eid = db.execute("SELECT MAX(entry_id) FROM journal").fetchone()[0]
    db.execute("INSERT INTO postings (entry_id, account, asset, amount) VALUES (?, 'cash', 'INR', 1)", (eid,))
    assert any("does not balance" in p for p in E.reconcile(db, "PAPER-1"))


# ---------------------------------------------------------------- blueprint checks

def test_duplicate_request_is_one_order_and_one_reservation(db, market, cfg):
    a = E.place(db, "PAPER-1", R("same", "ZX-UPSTREAM", "buy", "market", 10), market, cfg)
    b = E.place(db, "PAPER-1", R("same", "ZX-UPSTREAM", "buy", "market", 10), market, cfg)
    assert a["order_id"] == b["order_id"]
    assert db.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 1
    assert E.cash(db, "PAPER-1")[1] == a["reserved_cash"] > 0
    ok(db)


def test_simultaneous_sells_can_never_oversell(db, market, cfg):
    E.place(db, "PAPER-1", R("b", "ZX-UPSTREAM", "buy", "market", 100, validity="gtc"), market, cfg)
    E.step(db, "PAPER-1", "2026-09-29", market, cfg)
    E.place(db, "PAPER-1", R("s1", "ZX-UPSTREAM", "sell", "limit", 60, limit_paise=99_995, validity="gtc"), market, cfg)
    with pytest.raises(E.PaperError, match="only 40 unreserved"):
        E.place(db, "PAPER-1", R("s2", "ZX-UPSTREAM", "sell", "market", 60), market, cfg)
    assert E.positions(db, "PAPER-1")["ZX-UPSTREAM"] == (40, 60)
    ok(db)


def test_blocked_funds_stop_a_second_buy(db, market, cfg):
    db.execute("UPDATE paper_settings SET max_order_pct='100', max_position_pct='100'")
    E.place(db, "PAPER-1", R("big", "ZX-UPSTREAM", "buy", "limit", 3000, limit_paise=30_000), market, cfg)  # ₹9 lakh
    with pytest.raises(E.PaperError, match="not enough free virtual cash"):
        E.place(db, "PAPER-1", R("more", "ZX-UPSTREAM", "buy", "limit", 500, limit_paise=30_000), market, cfg)
    ok(db)


def test_gap_through_a_stop_fills_at_the_worse_open(db, market, cfg):
    E.place(db, "PAPER-1", R("b", "ZX-TROUBLED", "buy", "market", 400, validity="gtc"), market, cfg)
    E.step(db, "PAPER-1", "2026-10-02", market, cfg)
    o = E.place(db, "PAPER-1", R("stop", "ZX-TROUBLED", "sell", "stop", 400, trigger_paise=36_000, validity="gtc"), market, cfg)
    E.step(db, "PAPER-1", "2026-11-20", market, cfg)
    f = db.execute("SELECT * FROM fills WHERE order_id=?", (o["order_id"],)).fetchone()
    crash = market.bars["ZX-TROUBLED"]["2026-11-20"]
    assert f["sim_date"] == "2026-11-20" and f["price_paise"] < 36_000 / 3
    assert f["price_paise"] == tick_down(Decimal(crash.open) * Decimal("0.999"))
    assert "gapped below the stop" in f["note"] and "MODELLED" in f["note"]
    ok(db)


def test_split_changes_units_not_cost_and_cancels_open_orders(db, market, cfg):
    E.place(db, "PAPER-1", R("b", "ZX-SPLITCO", "buy", "market", 200, validity="gtc"), market, cfg)
    E.step(db, "PAPER-1", "2026-10-01", market, cfg)
    cost = db.execute("SELECT SUM(cost_paise) FROM paper_lots").fetchone()[0]
    pending = E.place(db, "PAPER-1", R("s", "ZX-SPLITCO", "sell", "limit", 100, limit_paise=500_000, validity="gtc"), market, cfg)
    E.step(db, "PAPER-1", "2026-10-15", market, cfg)
    assert sum(E.positions(db, "PAPER-1")["ZX-SPLITCO"]) == 1000
    assert db.execute("SELECT SUM(cost_paise) FROM paper_lots").fetchone()[0] == cost
    assert order(db, pending["order_id"])["status"] == "cancelled"
    ok(db)


def test_clone_is_isolated_from_the_manual_book(db, market, cfg):
    before = db.execute("SELECT * FROM lots WHERE book_id='MANUAL-1' ORDER BY lot_id").fetchall()
    E.clone_manual_book(db, "MANUAL-1", "CLONE-1", "copy", 0, cfg, "2026-12-17", market)
    assert E.positions(db, "CLONE-1")["ZX-UPSTREAM"] == (50, 0)
    note = E.settings(db, "CLONE-1")["snapshot_note"]
    assert "not copied (fractional fund units can't be traded here): ZX-INDEXFUND" in note
    assert "copied but not valued (no price data): ZX-HOLDCO" in note and "paise" not in note
    E.place(db, "CLONE-1", R("s", "ZX-UPSTREAM", "sell", "market", 50), market, cfg)
    E.step(db, "CLONE-1", "2026-12-17", market, cfg)  # nothing after the snapshot in the data; still no effect
    after = db.execute("SELECT * FROM lots WHERE book_id='MANUAL-1' ORDER BY lot_id").fetchall()
    assert [tuple(r) for r in before] == [tuple(r) for r in after]
    with pytest.raises(E.PaperError):
        E.reset_book(db, "CLONE-1", cfg)
    ok(db, "CLONE-1")


def test_manual_book_can_never_receive_an_order(db, market, cfg):
    with pytest.raises(E.PaperError):
        E.ensure_paper_book(db, "MANUAL-1", cfg, "2026-09-28")
    with pytest.raises(sqlite3.IntegrityError, match="never a manual"):
        db.execute("INSERT INTO orders (book_id, epoch, request_key, instrument_id, side, type, validity, qty, status) "
                   "VALUES ('MANUAL-1', 1, 'x', 'ZX-PAINTS', 'buy', 'market', 'day', 1, 'open')")


def test_reset_touches_only_the_chosen_paper_book(db, market, cfg):
    E.create_paper_book(db, "PAPER-2", "other", 50_000_000, cfg, "2026-09-28")
    E.place(db, "PAPER-2", R("x", "ZX-UPSTREAM", "buy", "market", 10, validity="gtc"), market, cfg)
    o = E.place(db, "PAPER-1", R("y", "ZX-UPSTREAM", "buy", "limit", 10, limit_paise=10_000, validity="gtc"), market, cfg)
    E.reset_book(db, "PAPER-1", cfg)
    assert order(db, o["order_id"])["status"] == "cancelled"
    assert E.cash(db, "PAPER-1") == (100_000_000, 0)
    assert E.cash(db, "PAPER-2")[1] > 0  # its reservation is untouched
    assert db.execute("SELECT COUNT(*) FROM lots WHERE book_id='MANUAL-1'").fetchone()[0] == 5
    ok(db)
    ok(db, "PAPER-2")


def test_restored_backup_reconciles_and_restore_will_not_overwrite_silently(db, market, cfg, tmp_path):
    E.place(db, "PAPER-1", R("b", "ZX-UPSTREAM", "buy", "market", 100, validity="gtc"), market, cfg)
    E.step(db, "PAPER-1", "2026-10-05", market, cfg)
    copy = E.backup(db, tmp_path / "backup.db")
    target = tmp_path / "restored.db"
    E.restore(copy, target)
    with pytest.raises(E.PaperError, match="exists"):
        E.restore(copy, target)
    restored = connect(target)
    E.init(restored)
    assert E.reconcile(restored, "PAPER-1") == []
    assert E.positions(restored, "PAPER-1") == E.positions(db, "PAPER-1")
    restored.close()


# ---------------------------------------------------------------- controls and refusals

def test_replay_clock_never_goes_back(db, market, cfg):
    E.step(db, "PAPER-1", "2026-10-05", market, cfg)
    with pytest.raises(E.PaperError, match="cannot go back"):
        E.step(db, "PAPER-1", "2026-10-01", market, cfg)


def test_approval_mode_and_expiry(db, market, cfg):
    E.set_mode(db, "PAPER-1", "approval")
    o = E.place(db, "PAPER-1", R("a", "ZX-UPSTREAM", "buy", "market", 10), market, cfg)
    assert o["status"] == "pending_approval" and E.cash(db, "PAPER-1")[1] == 0  # nothing set aside yet
    E.step(db, "PAPER-1", "2026-09-29", market, cfg)
    assert order(db, o["order_id"])["status"] == "expired"
    with pytest.raises(E.PaperError, match="automatic mode is not available"):
        E.set_mode(db, "PAPER-1", "automatic")


def test_kill_switch_cancels_and_releases_everything(db, market, cfg):
    E.place(db, "PAPER-1", R("a", "ZX-UPSTREAM", "buy", "limit", 10, limit_paise=10_000, validity="gtc"), market, cfg)
    assert E.kill_switch(db, "PAPER-1", True) == 1
    assert E.cash(db, "PAPER-1") == (100_000_000, 0)
    with pytest.raises(E.PaperError, match="kill switch"):
        E.place(db, "PAPER-1", R("b", "ZX-UPSTREAM", "buy", "market", 1), market, cfg)
    ok(db)


def test_day_orders_expire_and_release_their_cash(db, market, cfg):
    o = E.place(db, "PAPER-1", R("cheap", "ZX-UPSTREAM", "buy", "limit", 10, limit_paise=10_000), market, cfg)
    E.step(db, "PAPER-1", "2026-09-29", market, cfg)
    assert order(db, o["order_id"])["status"] == "expired" and E.cash(db, "PAPER-1")[1] == 0
    ok(db)


@pytest.mark.parametrize("req, message", [
    (R("q", "ZX-UPSTREAM", "buy", "market", 0), "whole number"),
    (R("q", "ZX-UPSTREAM", "buy", "limit", 1, limit_paise=10_001), "tick"),
    (R("q", "ZX-UPSTREAM", "buy", "limit", 1), "needs a limit"),
    (R("q", "ZX-UPSTREAM", "sell", "market", 1), "no short selling"),
    (R("q", "NOT-LISTED", "buy", "market", 1), "unsupported instrument"),
    (R("q", "ZX-UPSTREAM", "buy", "trailing", 1, trail_pct=Decimal(5)), "trailing stops are sell"),
    (R("q", "ZX-PAINTS", "buy", "market", 200), "size limit"),
])
def test_unsupported_or_unsafe_orders_are_refused(db, market, cfg, req, message):
    with pytest.raises(E.PaperError, match=message):
        E.place(db, "PAPER-1", req, market, cfg)
    ok(db)


def test_size_limits_never_block_a_sale(db, market, cfg):
    """Regression: limits cap added exposure. A position above the limit must still be sellable."""
    E.clone_manual_book(db, "MANUAL-1", "CLONE-1", "copy", 0, cfg, "2026-12-17", market)
    db.execute("UPDATE paper_settings SET max_order_pct='1', max_position_pct='1' WHERE book_id='CLONE-1'")
    assert E.place(db, "CLONE-1", R("s", "ZX-PAINTS", "sell", "market", 25), market, cfg)["status"] == "open"
    with pytest.raises(E.PaperError, match="size limit"):
        E.place(db, "CLONE-1", R("b", "ZX-PAINTS", "buy", "market", 1), market, cfg)


def test_stale_prices_refuse_new_orders(db, cfg):
    days = ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09"]
    m = E.Market({"OLD": {days[0]: bar(10_000, 10_100, 9_900, 10_000, d=days[0])},
                  "NEW": {d: bar(10_000, 10_100, 9_900, 10_000, d=d) for d in days}}, days, [], "SYNTHETIC")
    db.execute("UPDATE paper_settings SET sim_date=? WHERE book_id='PAPER-1'", (days[-1],))
    with pytest.raises(E.PaperError, match="stale"):
        E.place(db, "PAPER-1", R("q", "OLD", "buy", "market", 1), m, cfg)
    assert E.place(db, "PAPER-1", R("q2", "NEW", "buy", "market", 1), m, cfg)["status"] == "open"


def test_cli_demo_runs_clean(tmp_path):
    lines = []
    assert cli.run_demo(tmp_path / "demo.db", out=lines.append) == []
    text = "\n".join(lines)
    assert "REFUSED - paper orders can never target a manual book" in text
    assert "gapped below the stop" in text and "1000 units" in text and "reconcile live + restored copies: OK" in text


def test_csv_exports_are_exact_and_labelled(db, market, cfg, tmp_path):
    import csv
    from zavix.paper.export import export_book, export_holdings
    E.place(db, "PAPER-1", R("b", "ZX-UPSTREAM", "buy", "market", 10, validity="gtc"), market, cfg)
    E.step(db, "PAPER-1", "2026-09-29", market, cfg)
    files = {f.name: f for f in export_book(db, "PAPER-1", market, tmp_path)}
    fills = list(csv.DictReader(files["fills.csv"].open(encoding="utf-8-sig")))
    f = db.execute("SELECT * FROM fills").fetchone()
    assert fills[0]["price_rupees"] == f"{f['price_paise'] / 100:.2f}" and fills[0]["qty"] == "10"
    summary = dict(csv.reader(files["summary.csv"].open(encoding="utf-8-sig")))
    assert summary["reconciled"] == "yes" and "VIRTUAL" in summary["note"] and summary["price_mode"] == "SYNTHETIC"
    rows = list(csv.DictReader(export_holdings(db, tmp_path).open(encoding="utf-8-sig")))
    assert len(rows) == 5 and {r["book"] for r in rows} == {"MANUAL-1"}
