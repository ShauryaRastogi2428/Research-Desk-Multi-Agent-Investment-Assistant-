from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.agents import (
    AgentFinding,
    CompetitorAnalysisResult,
    EarningsAnalysisResult,
    FinancialAnalysisResult,
    NewsAnalysisResult,
    TechnicalAnalysisResult,
)
from app.schemas.contradiction import Contradiction
from app.schemas.data_layer import CompanyDataSnapshot, DataFreshnessItem
from app.schemas.debate import DebateArgument, JudgeVerdict
from app.schemas.evidence import EvidenceItem, EvidenceSummary
from app.schemas.report import Catalyst, ConfidenceBreakdown, ResearchThesis, RiskItem

AgentTaskKey = Literal["financial", "news", "technical", "competitor", "earnings"]


class ResearchRequest(BaseModel):
    """Input payload to start a new company research run."""

    query: str = Field(..., min_length=1, description="Company name, ticker, or research question")
    ticker: str | None = Field(default=None, description="Optional explicit ticker override")
    period: str = Field(default="6mo", pattern="^(1mo|3mo|6mo|1y|2y|5y)$")
    async_mode: bool = Field(
        default=False,
        description="When true, executes in background and returns run_id immediately",
    )


class ResearchPlan(BaseModel):
    """Execution plan created by the Orchestrator."""

    target_query: str
    resolved_ticker: str | None = None
    research_horizon: Literal["short_term", "medium_term", "long_term", "unspecified"] = (
        "unspecified"
    )
    tasks: list[AgentTaskKey] = Field(
        default_factory=lambda: ["financial", "news", "technical", "competitor", "earnings"]
    )
    focus_areas: list[str] = Field(default_factory=list)


class AgentTaskStatus(BaseModel):
    """Lifecycle status of an individual agent execution."""

    agent_name: str
    status: Literal["pending", "running", "completed", "failed", "skipped"] = "pending"
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error: str | None = None
    findings_count: int = 0


class CompletenessReport(BaseModel):
    """Validation summary produced after parallel agent execution."""

    is_complete: bool
    completed_agents: list[str] = Field(default_factory=list)
    failed_agents: list[str] = Field(default_factory=list)
    missing_sections: list[str] = Field(default_factory=list)
    completeness_ratio: float = Field(ge=0.0, le=1.0)


class ResearchState(BaseModel):
    """Validated shared state for a multi-agent research run."""

    research_run_id: str
    user_query: str
    company_name: str = ""
    ticker: str | None = None
    period: str = "6mo"
    status: Literal["pending", "running", "completed", "partial", "failed"] = "pending"

    plan: ResearchPlan | None = None
    snapshot: CompanyDataSnapshot | None = None

    financial_result: FinancialAnalysisResult | None = None
    news_result: NewsAnalysisResult | None = None
    technical_result: TechnicalAnalysisResult | None = None
    competitor_result: CompetitorAnalysisResult | None = None
    earnings_result: EarningsAnalysisResult | None = None

    financial_findings: list[AgentFinding] = Field(default_factory=list)
    news_findings: list[AgentFinding] = Field(default_factory=list)
    technical_findings: list[AgentFinding] = Field(default_factory=list)
    competitor_findings: list[AgentFinding] = Field(default_factory=list)
    earnings_findings: list[AgentFinding] = Field(default_factory=list)
    data_freshness: list[DataFreshnessItem] = Field(default_factory=list)

    evidence: list[EvidenceItem] = Field(default_factory=list)
    evidence_summary: EvidenceSummary | None = None
    contradictions: list[Contradiction] = Field(default_factory=list)

    bull_arguments: list[DebateArgument] = Field(default_factory=list)
    bear_arguments: list[DebateArgument] = Field(default_factory=list)
    judge_verdict: JudgeVerdict | None = None

    risks: list[RiskItem] = Field(default_factory=list)
    catalysts: list[Catalyst] = Field(default_factory=list)
    thesis: ResearchThesis | None = None
    confidence: ConfidenceBreakdown | None = None

    agent_statuses: dict[str, AgentTaskStatus] = Field(default_factory=dict)
    completeness: CompletenessReport | None = None
    errors: list[str] = Field(default_factory=list)

    created_at: datetime
    completed_at: datetime | None = None


class ResearchStatusResponse(BaseModel):
    """Lightweight status view for polling a research run."""

    research_run_id: str
    status: Literal["pending", "running", "completed", "partial", "failed"]
    company_name: str = ""
    ticker: str | None = None
    agent_statuses: dict[str, AgentTaskStatus] = Field(default_factory=dict)
    completeness: CompletenessReport | None = None
    errors: list[str] = Field(default_factory=list)
    created_at: datetime
    completed_at: datetime | None = None
