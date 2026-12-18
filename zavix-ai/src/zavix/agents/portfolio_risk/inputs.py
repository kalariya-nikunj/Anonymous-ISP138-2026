"""Inputs for Agent 03: prices and risk profiles."""

from __future__ import annotations

import json
import tomllib
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parents[4]
DEFAULT_PROFILES = ROOT / "config" / "risk_profiles.toml"


class PricePoint(BaseModel):
    instrument_id: str
    price: Decimal = Field(gt=0)  # rupees per unit; NAVs may have 4 decimals
    as_of: date
    source: str

    @field_validator("price")
    @classmethod
    def _precision(cls, v: Decimal) -> Decimal:
        if v.as_tuple().exponent < -4:
            raise ValueError("price has more than 4 decimal places")
        return v


class PriceFile(BaseModel):
    mode: Literal["SYNTHETIC", "MANUAL", "END OF DAY"]  # never LIVE: no permitted live source yet
    description: str
    prices: list[PricePoint]

    def known_at(self, day: date) -> dict[str, PricePoint]:
        """Latest price per instrument dated on or before `day`. Later prices are invisible."""
        out: dict[str, PricePoint] = {}
        for p in self.prices:
            if p.as_of <= day and (p.instrument_id not in out or p.as_of > out[p.instrument_id].as_of):
                out[p.instrument_id] = p
        return out


class RiskProfile(BaseModel):
    name: str
    description: str
    max_single_holding_pct: Decimal
    max_sector_pct: Decimal
    max_unknown_pct: Decimal
    stale_price_days: int = Field(ge=0)


def load_prices(path: Path) -> PriceFile:
    return PriceFile(**json.loads(Path(path).read_text(encoding="utf-8")))


def load_profiles(path: Path | None = None) -> dict[str, RiskProfile]:
    raw = tomllib.loads((path or DEFAULT_PROFILES).read_text(encoding="utf-8"))
    return {name: RiskProfile(name=name, **p) for name, p in raw["profiles"].items()}
