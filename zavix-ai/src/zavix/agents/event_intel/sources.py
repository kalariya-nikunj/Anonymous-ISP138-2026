"""Load the list of known sources from config/sources.toml."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, field_validator

DEFAULT_CONFIG = Path(__file__).resolve().parents[4] / "config" / "sources.toml"


class SourceConfig(BaseModel):
    id: str
    name: str
    publisher: str
    region: str
    url: str
    live_enabled: bool = False
    live_note: str = ""
    naive_time_zone: str = ""  # "" = reject dates without a zone, "IST" = assume IST
    kind: Literal["official", "media", "aggregator"] = "official"  # media/aggregator = unconfirmed leads

    @field_validator("url")
    @classmethod
    def _https_only(cls, v: str) -> str:
        if not v.startswith("https://"):
            raise ValueError("source URLs must use https://")
        return v

    @field_validator("naive_time_zone")
    @classmethod
    def _known_zone(cls, v: str) -> str:
        if v not in ("", "IST", "UTC"):
            raise ValueError("naive_time_zone must be '', 'IST' or 'UTC'")
        return v


class Registry(BaseModel):
    sources: dict[str, SourceConfig]
    not_covered: list[str]

    def get(self, source_id: str) -> SourceConfig:
        try:
            return self.sources[source_id]
        except KeyError:
            raise KeyError(f"unknown source id {source_id!r}; add it to config/sources.toml") from None


def load_registry(path: Path | None = None) -> Registry:
    raw = tomllib.loads((path or DEFAULT_CONFIG).read_text(encoding="utf-8"))
    sources = [SourceConfig(**s) for s in raw.get("source", [])]
    return Registry(
        sources={s.id: s for s in sources},
        not_covered=list(raw.get("coverage", {}).get("not_covered", [])),
    )
