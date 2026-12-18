"""Validated portfolio records."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

_ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


def isin_check_digit(first11: str) -> int:
    """ISO 6166 check digit: letters become numbers (A=10 ... Z=35), then the Luhn algorithm."""
    digits = "".join(str(int(c, 36)) for c in first11)
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 0:  # double every second digit, starting from the rightmost
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return (10 - total % 10) % 10


def is_valid_isin(isin: str) -> bool:
    return bool(_ISIN.match(isin)) and isin_check_digit(isin[:11]) == int(isin[11])


class Listing(BaseModel):
    exchange: Literal["NSE", "BSE"]
    symbol: str = Field(min_length=1, max_length=20)
    effective_from: date
    effective_to: date | None = None  # None = still current

    @field_validator("symbol")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()

    @model_validator(mode="after")
    def _order(self):
        if self.effective_to is not None and self.effective_to <= self.effective_from:
            raise ValueError("effective_to must be after effective_from")
        return self


class Instrument(BaseModel):
    instrument_id: str
    isin: str
    name: str
    type: Literal["equity", "etf", "mutual_fund"]
    sector: str | None = None  # None = unknown exposure (kept unknown, never guessed)
    synthetic: bool = False
    listings: list[Listing] = Field(default_factory=list)

    @field_validator("isin")
    @classmethod
    def _valid_isin(cls, v: str) -> str:
        if not is_valid_isin(v):
            raise ValueError(f"invalid ISIN {v!r} (format or check digit)")
        return v

    @model_validator(mode="after")
    def _funds_unlisted(self):
        if self.type == "mutual_fund" and self.listings:
            raise ValueError("mutual fund units are not exchange-listed; use an ETF for listed funds")
        if self.type != "mutual_fund" and not self.listings:
            raise ValueError("listed instruments need at least one listing")
        return self


class Book(BaseModel):
    book_id: str
    name: str
    kind: Literal["manual", "paper", "clone"]
    virtual_cash_paise: int | None = None  # paper books only
    parent_book_id: str | None = None  # clones only

    @model_validator(mode="after")
    def _kind_rules(self):
        if self.kind == "paper" and (self.virtual_cash_paise is None or self.virtual_cash_paise < 0):
            raise ValueError("paper books need a non-negative virtual cash balance")
        if self.kind == "manual" and self.virtual_cash_paise is not None:
            raise ValueError("manual books record real holdings and cannot hold virtual cash")
        if self.kind == "clone" and not self.parent_book_id:
            raise ValueError("clone books need a parent book")
        return self


class Lot(BaseModel):
    """One purchase. Several lots of the same stock stay separate (needed for tax later)."""

    lot_id: str
    book_id: str
    instrument_id: str
    acquired_on: date | None  # None only for an imported old average
    quantity: Decimal = Field(gt=0)
    cost_paise: int = Field(ge=0)  # total amount paid for the lot, excluding fees
    fees_paise: int = Field(default=0, ge=0)
    basis_complete: bool = True  # False = imported average; date, fees or lots unknown
    note: str = ""

    @model_validator(mode="after")
    def _incomplete_must_be_marked(self):
        if self.acquired_on is None and self.basis_complete:
            raise ValueError("a lot without a purchase date must be marked basis_complete=false")
        if self.quantity.as_tuple().exponent < -3:
            raise ValueError("quantity has more than 3 decimal places")
        return self


class Watchlist(BaseModel):
    watchlist_id: str
    name: str
    instrument_ids: list[str] = Field(default_factory=list)


class PortfolioFile(BaseModel):
    """An importable file. mode, created time and purpose are required (Milestone 0 gate)."""

    mode: Literal["SYNTHETIC", "MANUAL"]
    created_at: str
    purpose: str
    instruments: list[Instrument]
    books: list[Book]
    lots: list[Lot] = Field(default_factory=list)
    watchlists: list[Watchlist] = Field(default_factory=list)

    @model_validator(mode="after")
    def _synthetic_means_synthetic(self):
        if self.mode == "SYNTHETIC" and not all(i.synthetic for i in self.instruments):
            raise ValueError("a SYNTHETIC file may only contain instruments marked synthetic")
        return self
