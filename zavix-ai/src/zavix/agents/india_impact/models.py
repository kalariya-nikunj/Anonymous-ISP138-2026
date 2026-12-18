"""Validated inputs (driver signals, rule map) and outputs (impact notes)."""

from __future__ import annotations

import tomllib
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from zavix.core.timeutil import parse_utc_iso

DEFAULT_MAP = Path(__file__).resolve().parents[4] / "config" / "india_impact_map.toml"


class Direction(StrEnum):
    TAILWIND = "tailwind"
    HEADWIND = "headwind"
    MIXED = "mixed"
    UNCLEAR = "unclear"

    def flipped(self) -> "Direction":
        return {Direction.TAILWIND: Direction.HEADWIND, Direction.HEADWIND: Direction.TAILWIND}.get(self, self)


# ----------------------------------------------------------------- rule map

class EffectRule(BaseModel):
    sector: str
    label: str
    role: Literal["producer", "processor", "consumer", "exporter", "importer", "lender", "borrower", "indirect"]
    when_up: Direction
    when_down: Direction | None = None
    mechanism: str
    conditions: list[str] = Field(min_length=1)  # evidence that could make the hypothesis wrong
    confirm_with: list[str] = Field(min_length=1)

    def direction(self, up: bool) -> Direction:
        if up:
            return self.when_up
        return self.when_down or self.when_up.flipped()


class DriverRule(BaseModel):
    label: str
    kind: Literal["level", "policy"]
    unit: str = ""
    material_change_pct: Decimal | None = None
    up_word: str
    down_word: str
    channels: list[str] = Field(min_length=1)
    competing_explanations: list[str] = Field(min_length=1)
    needs_data: list[str] = Field(default_factory=list)
    effects: list[EffectRule] = Field(min_length=1)

    @model_validator(mode="after")
    def _level_needs_threshold(self):
        if self.kind == "level" and self.material_change_pct is None:
            raise ValueError("level drivers need material_change_pct")
        return self


class TransmissionMap(BaseModel):
    version: str
    status: str
    drivers: dict[str, DriverRule]


def load_map(path: Path | None = None) -> TransmissionMap:
    return TransmissionMap(**tomllib.loads((path or DEFAULT_MAP).read_text(encoding="utf-8")))


# ----------------------------------------------------------------- inputs

class DriverSignal(BaseModel):
    """One observed change in a driver. Corrections reuse signal_id with a higher version."""

    signal_id: str
    version: int = Field(default=1, ge=1)
    driver: str
    observed_at: str  # when this information became known (UTC ISO or with offset)
    source_type: Literal["official", "market_data", "media"]
    evidence_ids: list[str] = Field(min_length=1)
    description: str
    # level drivers
    previous_value: Decimal | None = None
    current_value: Decimal | None = None
    period: str | None = None
    # policy drivers
    decision: Literal["hike", "hold", "cut"] | None = None
    surprise: Literal["hawkish", "dovish", "in_line", "unknown"] = "unknown"
    consensus_evidence_id: str | None = None  # a timestamped consensus forecast is required to claim a surprise
    available_data: list[str] = Field(default_factory=list)  # e.g. ["US 10-year Treasury yield"]

    @field_validator("observed_at")
    @classmethod
    def _valid_time(cls, v: str) -> str:
        parse_utc_iso(v)
        return v


class Scenario(BaseModel):
    mode: Literal["FIXTURE", "MANUAL", "LIVE"]  # LIVE only for signals extracted from live official releases
    description: str
    default_as_of: str
    checked_drivers: list[str]  # drivers someone actually looked at (a quiet day is different from no data)
    signals: list[DriverSignal] = Field(default_factory=list)


# ----------------------------------------------------------------- outputs

class SectorEffect(BaseModel):
    sector: str
    label: str
    role: str
    direction: Direction
    mechanism: str
    conditions: list[str]
    confirm_with: list[str]


class DriverNote(BaseModel):
    signal: DriverSignal
    driver_label: str
    status: Literal["analysed", "withheld_unconfirmed", "below_threshold", "in_line", "unknown_driver", "invalid"]
    headline: str
    change_pct: Decimal | None = None
    move: Literal["up", "down", "none"] | None = None
    effects: list[SectorEffect] = Field(default_factory=list)
    channels: list[str] = Field(default_factory=list)
    competing_explanations: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    replaced_versions: list[int] = Field(default_factory=list)


class ImpactReport(BaseModel):
    as_of_utc: str
    mode: str
    map_version: str
    map_status: str
    notes: list[DriverNote]
    gaps: list[str]

    @property
    def analysed(self) -> list[DriverNote]:
        return [n for n in self.notes if n.status == "analysed"]
