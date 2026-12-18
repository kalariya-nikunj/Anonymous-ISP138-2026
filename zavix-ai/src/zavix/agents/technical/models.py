"""Validated inputs for Agent 06."""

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
DEFAULT_CONFIG = ROOT / "config" / "technical.toml"


def _time(v: str) -> str:
    parse_utc_iso(v)
    return v


IsoTime = Annotated[str, AfterValidator(_time)]


class Bar(BaseModel):
    """One daily OHLCV bar. Shape problems are NOT rejected here: the analysis rejects them with a reason."""
    instrument_id: str
    session_date: date
    open: Decimal = Field(gt=0)
    high: Decimal = Field(gt=0)
    low: Decimal = Field(gt=0)
    close: Decimal = Field(gt=0)
    volume: int = Field(ge=0)
    complete: bool = True  # False = the session is still trading
    received_at: IsoTime  # knowledge time

    def shape_problem(self) -> str | None:
        if self.high < max(self.open, self.close, self.low):
            return "high is below open, close or low"
        if self.low > min(self.open, self.close, self.high):
            return "low is above open, close or high"
        return None


class CorporateAction(BaseModel):
    instrument_id: str
    kind: Literal["split", "bonus"]
    ex_date: date
    shares_before: int = Field(gt=0)  # e.g. a 1:5 split: 1 share becomes 5
    shares_after: int = Field(gt=0)
    announced_at: IsoTime
    source: str

    @model_validator(mode="after")
    def _more_shares(self):
        if self.shares_after <= self.shares_before:
            raise ValueError("splits and bonuses increase the share count")
        return self

    @property
    def factor(self) -> Decimal:
        return Decimal(self.shares_after) / Decimal(self.shares_before)


class TechInstrument(BaseModel):
    instrument_id: str
    name: str
    price_band_pct: Decimal | None = None  # exchange circuit band, if known


class BarsFile(BaseModel):
    mode: Literal["SYNTHETIC", "MANUAL", "END OF DAY"]  # END OF DAY: real daily bars (Tej HQ); never LIVE
    description: str
    instruments: list[TechInstrument]
    bars: list[Bar]
    actions: list[CorporateAction] = Field(default_factory=list)


class Settings(BaseModel):
    big_move_pct: Decimal
    split_ratio_tolerance_pct: Decimal
    unusual_volume_ratio: Decimal
    volatility_window: int
    atr_window: int
    rsi_window: int
    pivot_window: int
    level_lookback: int
    year_bars: int


def load_file(path: Path) -> BarsFile:
    return BarsFile(**json.loads(Path(path).read_text(encoding="utf-8")))


def load_settings(path: Path | None = None) -> Settings:
    return Settings(**tomllib.loads((path or DEFAULT_CONFIG).read_text(encoding="utf-8")))
