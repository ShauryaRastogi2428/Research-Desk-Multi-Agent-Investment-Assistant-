from typing import Literal

from pydantic import BaseModel, Field


class DebateArgument(BaseModel):
    """Evidence-backed argument produced by BullAgent or BearAgent."""

    id: str
    side: Literal["bull", "bear"]
    rank: int = Field(ge=1)
    title: str
    claim: str
    evidence_ids: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    downside_mechanism: str | None = None
    risk_nature: Literal["temporary", "structural", "uncertain"] | None = None
    strength: float = Field(ge=0.0, le=1.0)


class JudgeVerdict(BaseModel):
    """Neutral adjudication comparing Bull and Bear cases without profit promises."""

    stronger_side: Literal["bull", "bear", "balanced", "insufficient_evidence"]
    summary: str
    bull_evidence_score: float = Field(ge=0.0, le=1.0)
    bear_evidence_score: float = Field(ge=0.0, le=1.0)
    strongest_bull_ids: list[str] = Field(default_factory=list)
    strongest_bear_ids: list[str] = Field(default_factory=list)
    unsupported_or_weak_claims: list[str] = Field(default_factory=list)
    unresolved_issues: list[str] = Field(default_factory=list)
    uncertainty_preserved: str
    llm_used: bool = False


class DebateResult(BaseModel):
    """Combined Bull/Bear/Judge debate payload."""

    bull_arguments: list[DebateArgument] = Field(default_factory=list)
    bear_arguments: list[DebateArgument] = Field(default_factory=list)
    judge_verdict: JudgeVerdict | None = None
