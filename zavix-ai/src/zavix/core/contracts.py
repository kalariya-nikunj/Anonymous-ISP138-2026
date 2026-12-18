"""The result contract every Zavix agent returns (from the blueprint).

Facts, inferred effects and measured predictions are separate fields, so a
reader (or the Evidence Reviewer agent) can always tell which is which.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class DataMode(StrEnum):
    LIVE = "LIVE"
    DELAYED = "DELAYED"
    END_OF_DAY = "END OF DAY"
    REPLAY = "REPLAY"
    MANUAL = "MANUAL"
    SYNTHETIC = "SYNTHETIC"
    FIXTURE = "FIXTURE"
    STALE = "STALE"


class AgentStatus(StrEnum):
    OK = "ok"
    PARTIAL = "partial"  # produced output but with known coverage gaps
    NO_DATA = "no_data"
    FAILED = "failed"


class AgentResult(BaseModel):
    agent: str
    agent_version: str
    as_of_utc: str = Field(description="Only information known at or before this time was used")
    data_modes: list[DataMode]
    summary: str
    facts: list[str] = Field(default_factory=list)
    inferred_effects: list[str] = Field(default_factory=list)  # empty for Agent 01: no inference
    predictions: list[str] = Field(default_factory=list)  # empty: no forecasts without evaluation
    evidence_ids: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    valid_until_utc: str | None = None
    status: AgentStatus
