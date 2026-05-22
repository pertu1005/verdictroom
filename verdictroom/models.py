"""Pydantic models for VerdictRoom domain objects."""

from typing import Literal, Optional

from pydantic import BaseModel, Field


VerdictLabel = str  # free-form, e.g. "guilty", "permissible", "yes", "no", "abstain"


class Juror(BaseModel):
    """A single juror persona on the panel."""

    id: str
    name: str
    age: int = Field(ge=18, le=120)
    profession: str
    ideology: str = ""
    background: str = ""
    bias_note: str = ""


class Vote(BaseModel):
    """A juror's vote on a single ballot/round."""

    juror_id: str
    verdict: VerdictLabel
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = ""


class Statement(BaseModel):
    """A juror's spoken statement during a round."""

    juror_id: str
    text: str
    targets: list[str] = []  # juror_ids whose arguments this statement addresses
    tokens: int = 0


class Round(BaseModel):
    """One full deliberation round."""

    index: int  # 1..N
    label: str
    statements: list[Statement] = []
    ballot: list[Vote] = []
    tally: dict[str, int] = {}  # verdict -> count
    notes: str = ""
    tokens: int = 0


class Verdict(BaseModel):
    """Final foreman-synthesized verdict."""

    majority_verdict: VerdictLabel
    majority_count: int
    minority_count: int
    majority_opinion: str
    dissenting_opinion: str
    key_turning_point: str = ""
    sentence_or_recommendation: str = ""
