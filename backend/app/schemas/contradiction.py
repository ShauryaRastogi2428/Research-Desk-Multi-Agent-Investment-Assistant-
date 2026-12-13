from typing import Literal

from pydantic import BaseModel, Field

ContradictionType = Literal[
    "numerical_conflict",
    "date_mismatch",
    "narrative_vs_metric",
    "source_disagreement",
    "stale_vs_current_data",
    "interpretation_disagreement",
]

ContradictionSeverity = Literal["high", "medium", "low"]
ContradictionStatus = Literal["unresolved", "resolved", "partially_explained"]


class Contradiction(BaseModel):
    """Detected conflict or inconsistency across agents, metrics, or sources."""

    id: str
    contradiction_type: ContradictionType
    severity: ContradictionSeverity
    status: ContradictionStatus = "unresolved"
    title: str
    agent_a: str
    agent_b: str
    claim_a: str
    claim_b: str
    evidence_ids: list[str] = Field(default_factory=list)
    explanation: str
    investigation_question: str
