import operator
from datetime import datetime
from typing import Annotated, TypedDict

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
from app.schemas.research import (
    AgentTaskStatus,
    CompletenessReport,
    ResearchPlan,
    ResearchState,
)


def _merge_statuses(
    left: dict[str, AgentTaskStatus], right: dict[str, AgentTaskStatus]
) -> dict[str, AgentTaskStatus]:
    merged = dict(left)
    merged.update(right)
    return merged


class GraphState(TypedDict, total=False):
    """LangGraph internal state supporting concurrent parallel node updates."""

    research_run_id: str
    user_query: str
    company_name: str
    ticker: str | None
    period: str
    status: str

    plan: ResearchPlan | None
    snapshot: CompanyDataSnapshot | None

    financial_result: FinancialAnalysisResult | None
    news_result: NewsAnalysisResult | None
    technical_result: TechnicalAnalysisResult | None
    competitor_result: CompetitorAnalysisResult | None
    earnings_result: EarningsAnalysisResult | None

    financial_findings: list[AgentFinding]
    news_findings: list[AgentFinding]
    technical_findings: list[AgentFinding]
    competitor_findings: list[AgentFinding]
    earnings_findings: list[AgentFinding]
    data_freshness: list[DataFreshnessItem]

    evidence: list[EvidenceItem]
    evidence_summary: EvidenceSummary | None
    contradictions: list[Contradiction]

    bull_arguments: list[DebateArgument]
    bear_arguments: list[DebateArgument]
    judge_verdict: JudgeVerdict | None

    risks: list[RiskItem]
    catalysts: list[Catalyst]
    thesis: ResearchThesis | None
    confidence: ConfidenceBreakdown | None

    agent_statuses: Annotated[dict[str, AgentTaskStatus], _merge_statuses]
    completeness: CompletenessReport | None
    errors: Annotated[list[str], operator.add]

    created_at: datetime
    completed_at: datetime | None


def graph_state_to_research_state(state: GraphState) -> ResearchState:
    """Validate and convert LangGraph TypedDict state into Pydantic ResearchState."""
    return ResearchState(
        research_run_id=state["research_run_id"],
        user_query=state["user_query"],
        company_name=state.get("company_name", ""),
        ticker=state.get("ticker"),
        period=state.get("period", "6mo"),
        status=state.get("status", "pending"),  # type: ignore[arg-type]
        plan=state.get("plan"),
        snapshot=state.get("snapshot"),
        financial_result=state.get("financial_result"),
        news_result=state.get("news_result"),
        technical_result=state.get("technical_result"),
        competitor_result=state.get("competitor_result"),
        earnings_result=state.get("earnings_result"),
        financial_findings=state.get("financial_findings", []),
        news_findings=state.get("news_findings", []),
        technical_findings=state.get("technical_findings", []),
        competitor_findings=state.get("competitor_findings", []),
        earnings_findings=state.get("earnings_findings", []),
        data_freshness=state.get("data_freshness", []),
        evidence=state.get("evidence", []),
        evidence_summary=state.get("evidence_summary"),
        contradictions=state.get("contradictions", []),
        bull_arguments=state.get("bull_arguments", []),
        bear_arguments=state.get("bear_arguments", []),
        judge_verdict=state.get("judge_verdict"),
        risks=state.get("risks", []),
        catalysts=state.get("catalysts", []),
        thesis=state.get("thesis"),
        confidence=state.get("confidence"),
        agent_statuses=state.get("agent_statuses", {}),
        completeness=state.get("completeness"),
        errors=state.get("errors", []),
        created_at=state["created_at"],
        completed_at=state.get("completed_at"),
    )
