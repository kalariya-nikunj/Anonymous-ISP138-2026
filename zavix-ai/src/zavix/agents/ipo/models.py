"""Validated inputs for Agent 07. Crore amounts are exact Decimals; prices are rupees per share."""

from __future__ import annotations

import json
import tomllib
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, model_validator

from zavix.core.timeutil import parse_utc_iso

ROOT = Path(__file__).resolve().parents[4]
DEFAULT_CONFIG = ROOT / "config" / "ipo.toml"


def _time(v: str) -> str:
    parse_utc_iso(v)
    return v


IsoTime = Annotated[str, AfterValidator(_time)]


class UseOfFunds(BaseModel):
    purpose: str
    crore: Decimal = Field(ge=0)


class Peer(BaseModel):
    name: str
    pe: Decimal = Field(gt=0)


class OfferDocument(BaseModel):
    """One filed version of an issue's terms. A later version replaces earlier terms from its filing time."""
    issue_id: str
    version: int = Field(ge=1)
    doc_type: Literal["DRHP", "RHP", "Addendum", "Prospectus"]
    filed_at: IsoTime
    company: str
    board: Literal["mainboard", "sme"]
    sector: str | None = None
    price_band_low: Decimal = Field(gt=0)
    price_band_high: Decimal = Field(gt=0)
    lot_size: int = Field(gt=0)
    open_date: date
    close_date: date
    listing_date: date | None = None
    fresh_issue_crore: Decimal = Field(ge=0)
    ofs_crore: Decimal = Field(ge=0)
    uses_of_fresh_issue: list[UseOfFunds] = Field(default_factory=list)
    post_issue_shares: int = Field(gt=0)
    net_profit_crore: Decimal  # latest full year, from the document
    revenue_crore: Decimal = Field(ge=0)
    promoter_post_issue_pct: Decimal | None = None
    reservation: dict[str, Decimal] = Field(default_factory=dict)  # category -> % of the issue
    peers: list[Peer] = Field(default_factory=list)
    risk_factors: list[str] = Field(default_factory=list)
    source: str

    @model_validator(mode="after")
    def _sane(self):
        if self.price_band_high < self.price_band_low:
            raise ValueError("price band upper end is below the lower end")
        if self.close_date < self.open_date:
            raise ValueError("issue closes before it opens")
        if self.listing_date and self.listing_date < self.close_date:
            raise ValueError("listing before the issue closes")
        if self.reservation and abs(sum(self.reservation.values()) - 100) > Decimal("0.01"):
            raise ValueError("reservation percentages must add up to 100")
        return self


class SubscriptionSnapshot(BaseModel):
    issue_id: str
    taken_at: IsoTime
    times_subscribed: dict[str, Decimal]  # category -> times (e.g. "qib": 1.5)
    source: str  # should be the exchange's own bid data


class GreyMarketQuote(BaseModel):
    """Unofficial, unregulated chatter. Stored only so the report can say it exists and is NOT used."""
    issue_id: str
    observed_at: IsoTime
    premium_rupees: Decimal
    source: str


class IpoFile(BaseModel):
    mode: Literal["SYNTHETIC", "MANUAL"]
    description: str
    documents: list[OfferDocument]
    subscriptions: list[SubscriptionSnapshot] = Field(default_factory=list)
    grey_market: list[GreyMarketQuote] = Field(default_factory=list)


class Settings(BaseModel):
    ofs_share_flag_pct: Decimal
    pe_vs_peer_ratio: Decimal
    objects_tolerance_crore: Decimal
    subscription_stale_hours: int
    promoter_post_issue_flag_pct: Decimal


def load_file(path: Path) -> IpoFile:
    return IpoFile(**json.loads(Path(path).read_text(encoding="utf-8")))


def load_settings(path: Path | None = None) -> Settings:
    return Settings(**tomllib.loads((path or DEFAULT_CONFIG).read_text(encoding="utf-8")))
