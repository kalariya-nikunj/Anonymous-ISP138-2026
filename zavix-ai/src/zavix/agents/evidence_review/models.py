"""Claims, evidence and verdicts."""

from __future__ import annotations

from decimal import Decimal
from enum import IntEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from zavix.core.timeutil import parse_utc_iso

SourceKind = Literal["official", "market_data", "media", "aggregator", "agent_output"]


class Evidence(BaseModel):
    evidence_id: str
    source_kind: SourceKind
    observed_at: str  # when it became known to us (knowledge time)
    published_at: str | None = None  # when the publisher dated it
    text: str = ""
    values: list[Decimal] = Field(default_factory=list)  # numbers the evidence states directly
    root: str  # items with the same root are copies of one story (counted once)
    mode: str = "FIXTURE"
    superseded_by: str | None = None  # id of a newer version, if one was known at the claim time
    self_reported: bool = False  # came from the same hand-made file as the claim: cannot be checked independently
    # A calculation record: numbers an agent COMPUTED from the `inputs` evidence. It supports a claim only with a
    # "not rechecked" warning, its inputs must exist and be timely, and it never counts as an independent source.
    derived: bool = False
    inputs: list[str] = Field(default_factory=list)

    @field_validator("observed_at", "published_at")
    @classmethod
    def _times(cls, v: str | None) -> str | None:
        if v is not None:
            parse_utc_iso(v)
        return v


class Claim(BaseModel):
    claim_id: str
    produced_by: str
    kind: Literal["fact", "inferred_effect", "prediction"]
    text: str
    evidence_ids: list[str] = Field(default_factory=list)
    as_of: str  # the time the claim speaks for; evidence known later must not be used
    subject: str | None = None  # e.g. "crude_oil|paints" - used to spot contradictions
    direction: str | None = None

    @field_validator("as_of")
    @classmethod
    def _time(cls, v: str) -> str:
        parse_utc_iso(v)
        return v


class Verdict(IntEnum):
    """Ordered by severity: the worst finding decides."""
    RELEASE = 0
    QUALIFY = 1
    WITHHOLD = 2
    REJECT = 3

    @property
    def word(self) -> str:
        return self.name.lower()


class Finding(BaseModel):
    code: str
    verdict: Verdict
    message: str


class ClaimReview(BaseModel):
    claim: Claim
    verdict: Verdict
    findings: list[Finding]
    independent_sources: int


class ClaimBundle(BaseModel):
    mode: Literal["FIXTURE", "MANUAL"]
    description: str
    claims: list[Claim]
    evidence: list[Evidence] = Field(default_factory=list)
