from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.agents import ClaimType

EvidenceType = Literal[
    "filing",
    "financial_data",
    "market_data",
    "news",
    "company_announcement",
    "calculated_metric",
    "peer_data",
]


class EvidenceItem(BaseModel):
    """Normalized, traceable evidence record linked to findings and claims."""

    id: str
    source_name: str
    source_url: str | None = None
    source_date: datetime | None = None
    retrieved_at: datetime
    evidence_type: EvidenceType
    claim_type: ClaimType
    claim: str
    excerpt: str | None = None
    value: float | str | None = None
    unit: str | None = None
    reliability: float = Field(ge=0.0, le=1.0)
    agent_name: str
    linked_finding_ids: list[str] = Field(default_factory=list)


class EvidenceSummary(BaseModel):
    """Aggregated traceability metrics for a research run's evidence pool."""

    total_items: int
    by_evidence_type: dict[str, int] = Field(default_factory=dict)
    by_claim_type: dict[str, int] = Field(default_factory=dict)
    average_reliability: float = Field(ge=0.0, le=1.0)
    findings_linked_count: int
    ungrounded_findings_count: int
