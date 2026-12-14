from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.contradiction import Contradiction
from app.schemas.debate import JudgeVerdict

RiskCategory = Literal[
    "business",
    "financial",
    "market",
    "regulatory",
    "governance",
    "concentration",
]
SeverityLevel = Literal["high", "medium", "low"]


class RiskItem(BaseModel):
    """Categorized risk item grounded in evidence."""

    id: str
    category: RiskCategory
    severity: SeverityLevel
    title: str
    description: str
    evidence_ids: list[str] = Field(default_factory=list)
    mitigant_or_watchpoint: str


class Catalyst(BaseModel):
    """Material upcoming or recent catalyst extracted from news/filings."""

    id: str
    category: Literal[
        "earnings",
        "contract",
        "product_launch",
        "regulatory",
        "m_and_a",
        "industry",
    ]
    title: str
    description: str
    expected_timeframe: str
    evidence_ids: list[str] = Field(default_factory=list)


class Hypothesis(BaseModel):
    """Hypothesis-driven investigation record."""

    id: str
    statement: str
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    opposing_evidence_ids: list[str] = Field(default_factory=list)
    verdict: Literal["supported", "challenged", "inconclusive"]
    unresolved_questions: list[str] = Field(default_factory=list)


class ConfidenceDimension(BaseModel):
    """Single transparent scoring dimension of Research Confidence."""

    name: str
    score: float = Field(ge=0.0)
    max_score: float = Field(gt=0.0)
    explanation: str


class ConfidenceBreakdown(BaseModel):
    """Transparent 0-100 Research Confidence Score (not a profit probability)."""

    total_score: float = Field(ge=0.0, le=100.0)
    dimensions: list[ConfidenceDimension] = Field(default_factory=list)
    strong_points: list[str] = Field(default_factory=list)
    weak_points: list[str] = Field(default_factory=list)
    evidence_coverage_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    contradiction_count: int = 0
    unresolved_contradiction_count: int = 0
    disclaimer: str = (
        "Research Confidence measures evidence completeness, source quality, and agreement—"
        "it is NOT a probability of profit."
    )


class ResearchThesis(BaseModel):
    """Final structured research thesis separating facts, calculations, and interpretation."""

    company_name: str
    ticker: str
    research_horizon: str
    executive_summary: str
    fact_highlights: list[str] = Field(default_factory=list)
    calculation_highlights: list[str] = Field(default_factory=list)
    interpretation_highlights: list[str] = Field(default_factory=list)
    thesis_statement: str
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    key_evidence_ids: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "The Research Desk is an AI-assisted research and education tool. It does not guarantee "
        "returns and does not replace professional financial advice or the user's own judgment."
    )
    llm_used: bool = False


class ResearchReport(BaseModel):
    """Consolidated final report returned by GET /api/research/{run_id}/report."""

    research_run_id: str
    company_name: str
    ticker: str | None = None
    generated_at: datetime
    risks: list[RiskItem] = Field(default_factory=list)
    catalysts: list[Catalyst] = Field(default_factory=list)
    thesis: ResearchThesis | None = None
    confidence: ConfidenceBreakdown | None = None
    judge_verdict: JudgeVerdict | None = None
    contradictions: list[Contradiction] = Field(default_factory=list)
