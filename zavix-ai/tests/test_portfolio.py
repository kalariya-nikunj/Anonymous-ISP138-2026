"""Portfolio records: ISINs, symbol history, book separation, lots, holdings, watchlists."""

from __future__ import annotations

import json
import sqlite3
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from tests.conftest import ROOT
from zavix.portfolio import cli
from zavix.portfolio.models import Book, Instrument, Lot, PortfolioFile, is_valid_isin
from zavix.portfolio.store import add_instrument, add_manual_lot, connect, holdings, import_file, resolve_symbol, \
    symbol_on, watchlist_items

SAMPLE = ROOT / "fixtures" / "portfolio" / "sample_portfolio.json"


@pytest.fixture
def db(tmp_path):
    conn = connect(tmp_path / "p.db")
    import_file(conn, cli.load_file(SAMPLE), origin="test")
    yield conn
    conn.close()


def sample_dict():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- identifiers

@pytest.mark.parametrize("isin, ok", [
    ("US0378331005", True), ("INE002A01018", True), ("ZZZAVX000017", True),
    ("INE002A01019", False),  # wrong check digit
    ("INE002A0101", False), ("ine002a01018", False), ("IN-002A01018", False),
])
def test_isin_validation(isin, ok):
    assert is_valid_isin(isin) is ok


def test_symbol_history_resolves_by_date(db):
    assert resolve_symbol(db, "NSE", "ZEXCOLOR", date(2024, 12, 31)) == "ZX-PAINTS"
    assert resolve_symbol(db, "NSE", "ZEXCOLOR", date(2025, 4, 1)) is None  # renamed that day
    assert resolve_symbol(db, "NSE", "zexpaint", date(2025, 4, 1)) == "ZX-PAINTS"
    assert symbol_on(db, "ZX-PAINTS", "NSE", date(2020, 1, 1)) == "ZEXCOLOR"
    assert resolve_symbol(db, "BSE", "999041", date(2026, 1, 1)) == "ZX-ITSERV"


def test_one_symbol_cannot_belong_to_two_instruments_at_once(db):
    clash = Instrument(instrument_id="ZX-OTHER", isin="ZZZAVX000066", name="x", type="equity", synthetic=True,
                       listings=[{"exchange": "NSE", "symbol": "ZEXUP", "effective_from": "2020-01-01"}])
    with pytest.raises(ValueError, match="already belongs"):
        add_instrument(db, clash)


def test_reusing_an_old_symbol_after_it_was_freed_is_allowed(db):
    reuse = Instrument(instrument_id="ZX-NEWCO", isin="ZZZAVX000074", name="x", type="equity", synthetic=True,
                       listings=[{"exchange": "NSE", "symbol": "ZEXCOLOR", "effective_from": "2026-01-01"}])
    add_instrument(db, reuse)
    assert resolve_symbol(db, "NSE", "ZEXCOLOR", date(2024, 1, 1)) == "ZX-PAINTS"
    assert resolve_symbol(db, "NSE", "ZEXCOLOR", date(2026, 6, 1)) == "ZX-NEWCO"


def test_funds_are_unlisted_and_stocks_are_listed():
    with pytest.raises(ValidationError):
        Instrument(instrument_id="a", isin="ZZZAVF000019", name="f", type="mutual_fund",
                   listings=[{"exchange": "NSE", "symbol": "F", "effective_from": "2020-01-01"}])
    with pytest.raises(ValidationError):
        Instrument(instrument_id="a", isin="ZZZAVX000017", name="s", type="equity", listings=[])


# ---------------------------------------------------------------- books stay separate

def test_manual_lots_cannot_enter_a_paper_book_even_bypassing_validation(db):
    lot = Lot(lot_id="X1", book_id="PAPER-1", instrument_id="ZX-UPSTREAM", acquired_on=date(2026, 1, 1),
              quantity=Decimal("1"), cost_paise=100)
    with pytest.raises(sqlite3.IntegrityError, match="manual books"):
        add_manual_lot(db, lot)


def test_manual_books_cannot_hold_virtual_cash():
    with pytest.raises(ValidationError):
        Book(book_id="M", name="m", kind="manual", virtual_cash_paise=100)


def test_database_also_refuses_virtual_cash_in_a_manual_book(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO books VALUES ('M2', 'm', 'manual', 500, NULL)")


def test_paper_book_starts_empty_with_virtual_cash_only(db):
    assert holdings(db, "PAPER-1") == []
    assert db.execute("SELECT virtual_cash_paise FROM books WHERE book_id='PAPER-1'").fetchone()[0] == 100000000


# ---------------------------------------------------------------- lots and holdings

def test_holdings_sum_lots_exactly(db):
    h = {x.instrument_id: x for x in holdings(db, "MANUAL-1")}
    up = h["ZX-UPSTREAM"]
    assert (up.quantity, up.lots, up.cost_paise, up.fees_paise) == (Decimal(50), 2, 1545000, 3160)
    assert up.average_cost_paise == 30963  # (1545000 + 3160) / 50 = 30963.2 -> 30963 paise
    assert h["ZX-INDEXFUND"].quantity == Decimal("152.347")
    assert h["ZX-INDEXFUND"].average_cost_paise == 3282  # 500000 / 152.347 = 3281.98


def test_imported_average_stays_incomplete(db):
    paints = next(x for x in holdings(db, "MANUAL-1") if x.instrument_id == "ZX-PAINTS")
    assert paints.basis_complete is False and paints.average_cost_paise is None


def test_lot_without_a_date_must_be_marked_incomplete():
    with pytest.raises(ValidationError):
        Lot(lot_id="x", book_id="b", instrument_id="i", acquired_on=None, quantity=Decimal(1), cost_paise=1)


@pytest.mark.parametrize("field, value", [("quantity", "0"), ("quantity", "-1"), ("quantity", "1.0001"),
                                          ("cost_paise", -1), ("fees_paise", -5)])
def test_invalid_lot_values_are_rejected(field, value):
    base = dict(lot_id="x", book_id="b", instrument_id="i", acquired_on=date(2026, 1, 1), quantity="1",
                cost_paise=100)
    base[field] = value
    with pytest.raises(ValidationError):
        Lot(**base)


def test_unknown_sector_stays_unknown(db):
    h = {x.instrument_id: x for x in holdings(db, "MANUAL-1")}
    assert h["ZX-HOLDCO"].sector is None  # never guessed


def test_watchlist_has_no_quantities_and_is_not_a_holding(db):
    watched = {r["instrument_id"] for r in watchlist_items(db, "W1")}
    held = {x.instrument_id for x in holdings(db, "MANUAL-1")}
    assert watched == {"ZX-FUELRETAIL", "ZX-ITSERV", "ZX-UPSTREAM"}
    assert "ZX-FUELRETAIL" not in held and "ZX-ITSERV" not in held
    cols = [c[1] for c in db.execute("PRAGMA table_info(watchlist_items)")]
    assert cols == ["watchlist_id", "instrument_id"]  # structurally cannot carry a quantity


# ---------------------------------------------------------------- import rules (Milestone 0 gate)

def test_import_records_mode_time_and_purpose(db):
    row = db.execute("SELECT mode, created_at, purpose FROM imports").fetchone()
    assert row["mode"] == "SYNTHETIC" and row["created_at"] and "Testing" in row["purpose"]


def test_synthetic_file_cannot_contain_real_instruments():
    data = sample_dict()
    data["instruments"][0]["synthetic"] = False
    with pytest.raises(ValidationError):
        PortfolioFile(**data)


def test_failed_import_leaves_nothing_behind(tmp_path):
    data = sample_dict()
    data["lots"].append({"lot_id": "BAD", "book_id": "PAPER-1", "instrument_id": "ZX-UPSTREAM",
                         "acquired_on": "2026-01-01", "quantity": "1", "cost_paise": 1})
    conn = connect(tmp_path / "p.db")
    with pytest.raises(sqlite3.IntegrityError):
        import_file(conn, PortfolioFile(**data), origin="test")
    assert conn.execute("SELECT COUNT(*) FROM instruments").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM imports").fetchone()[0] == 0


def test_sample_sectors_match_agent_02_rule_map():
    from zavix.agents.india_impact.models import load_map
    known = {e.sector for d in load_map().drivers.values() for e in d.effects}
    sectors = {i["sector"] for i in sample_dict()["instruments"] if i["sector"]}
    assert sectors <= known


def test_cli_refuses_to_overwrite_an_existing_database(tmp_path, capsys):
    db = tmp_path / "p.db"
    assert cli.main(["--db", str(db), "load-sample"]) == 0
    assert cli.main(["--db", str(db), "load-sample"]) == 1
    assert cli.main(["--db", str(db), "show"]) == 0
    out = capsys.readouterr().out
    assert "INCOMPLETE" in out and "₹10,00,000.00" in out and "no weight in any P&L" in out
    assert "unavailable - no permitted price source" in out
