"""Validated inputs for Agent 05. Figures in INR crore are exact Decimals."""

from __future__ import annotations

import json
import tomllib
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, field_validator, model_validator

from zavix.core.timeutil import parse_utc_iso
from zavix.portfolio.models import is_valid_isin

ROOT = Path(__file__).resolve().parents[4]
DEFAULT_CONFIG = ROOT / "config" / "fundamentals.toml"


def _time(v: str) -> str:
    parse_utc_iso(v)
    return v


IsoTime = Annotated[str, AfterValidator(_time)]  # an ISO time with an offset, checked on load


class Company(BaseModel):
    instrument_id: str
    isin: str
    name: str
    sector: str | None = None

    @field_validator("isin")
    @classmethod
    def _isin(cls, v: str) -> str:
        if not is_valid_isin(v):
            raise ValueError(f"invalid ISIN {v!r}")
        return v


class QuarterResult(BaseModel):
    instrument_id: str
    period_end: date
    filed_at: IsoTime  # knowledge time: results are invisible before this
    revenue: Decimal = Field(ge=0)
    ebitda: Decimal
    net_profit: Decimal
    eps: Decimal  # rupees per share for the quarter
    consolidated: bool = True
    source: str


    @property
    def evidence_id(self) -> str:
        return f"RES:{self.instrument_id}:{self.period_end}:{self.filed_at[:10]}"


class Shareholding(BaseModel):
    instrument_id: str
    quarter_end: date
    filed_at: IsoTime
    promoter_pct: Decimal = Field(ge=0, le=100)
    pledged_pct: Decimal = Field(ge=0, le=100)  # pledged promoter shares as % of total shares
    fii_pct: Decimal = Field(ge=0, le=100)
    dii_pct: Decimal = Field(ge=0, le=100)
    public_pct: Decimal = Field(ge=0, le=100)
    source: str


    @model_validator(mode="after")
    def _adds_up(self):
        total = self.promoter_pct + self.fii_pct + self.dii_pct + self.public_pct
        if abs(total - 100) > Decimal("0.05"):
            raise ValueError(f"shareholding adds to {total}%, not 100%")
        if self.pledged_pct > self.promoter_pct:
            raise ValueError("pledged shares cannot exceed the promoter stake")
        return self


class FundHolding(BaseModel):
    name: str
    isin: str
    sector: str | None = None
    weight_pct: Decimal = Field(gt=0, le=100)


class Mandate(BaseModel):
    min_equity_pct: Decimal | None = None
    max_single_stock_pct: Decimal | None = None


class Factsheet(BaseModel):
    fund_id: str
    fund_name: str
    category: str
    portfolio_as_of: date  # the date the holdings describe
    published_at: IsoTime  # knowledge time
    cash_pct: Decimal = Field(ge=0, le=100)
    mandate: Mandate = Field(default_factory=Mandate)
    holdings: list[FundHolding]
    source: str


    @property
    def disclosed_pct(self) -> Decimal:
        return sum((h.weight_pct for h in self.holdings), Decimal(0)) + self.cash_pct


class FundamentalsFile(BaseModel):
    mode: Literal["SYNTHETIC", "MANUAL"]
    description: str
    companies: list[Company]
    results: list[QuarterResult] = Field(default_factory=list)
    shareholding: list[Shareholding] = Field(default_factory=list)
    factsheets: list[Factsheet] = Field(default_factory=list)


class Thresholds(BaseModel):
    revenue_yoy_pct: Decimal
    net_profit_yoy_pct: Decimal
    margin_change_bps: int
    min_peers: int
    promoter_change_pp: Decimal
    pledge_increase_pp: Decimal
    max_factsheet_age_days: int
    complete_tolerance_pct: Decimal


def load_file(path: Path) -> FundamentalsFile:
    return FundamentalsFile(**json.loads(Path(path).read_text(encoding="utf-8")))


def load_thresholds(path: Path | None = None) -> Thresholds:
    raw = tomllib.loads((path or DEFAULT_CONFIG).read_text(encoding="utf-8"))
    return Thresholds(**raw["company"], **raw["shareholding"], **raw["fund"])
