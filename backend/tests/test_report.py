from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.agents.competitor import CompetitorAgent
from app.agents.confidence import ConfidenceScorer
from app.agents.financial import FinancialAgent
from app.agents.news import NewsAgent
from app.agents.risk import RiskAgent
from app.agents.technical import TechnicalAgent
from app.agents.thesis import ThesisAgent
from app.api.routes.research import get_research_service
from app.graph.orchestrator import ResearchOrchestrator
from app.llm.openai_client import NoOpLLMClient
from app.main import app
from app.schemas.agents import (
    AgentFinding,
    FinancialAnalysisResult,
    NewsAnalysisResult,
    NewsEventItem,
    TechnicalAnalysisResult,
    TechnicalIndicators,
)
from app.schemas.contradiction import Contradiction
from app.schemas.data_layer import (
    CompanyDataSnapshot,
    CompanyProfile,
    FinancialStatementSnapshot,
    MarketDataBundle,
    NewsArticleItem,
    PriceBar,
)
from app.schemas.evidence import EvidenceItem, EvidenceSummary
from app.schemas.research import CompletenessReport
from app.services.research_service import ResearchService


def test_risk_agent_extracts_risks_and_catalysts() -> None:
    now = datetime.now(UTC)
    fin = FinancialAnalysisResult(
        ticker="TEST",
        company_name="Test Corp",
        summary="High leverage",
        health_assessment="Elevated debt",
        metrics=FinancialStatementSnapshot(period="TTM", debt_to_equity=180.0),
    )
    news = NewsAnalysisResult(
        ticker="TEST",
        overall_sentiment="mixed",
        summary="Mixed",
        events=[
            NewsEventItem(
                title="Company signs major cloud contract",
                url="https://example.com/1",
                source_name="Reuters",
                published_at=now,
                event_type="contract",
                affected_area="Cloud",
                direction="positive",
                importance="high",
                fact_summary="Signed multi-year contract.",
                interpretation="Supports backlog.",
            ),
            NewsEventItem(
                title="Regulator opens antitrust inquiry",
                url="https://example.com/2",
                source_name="Bloomberg",
                published_at=now,
                event_type="regulatory",
                affected_area="Compliance",
                direction="negative",
                importance="high",
                fact_summary="Antitrust review initiated.",
                interpretation="Creates legal overhang.",
            ),
        ],
    )
    tech = TechnicalAnalysisResult(
        ticker="TEST",
        summary="Volatile",
        indicators=TechnicalIndicators(
            volatility_30d_annualized=42.0, max_drawdown_pct=-20.0, trend_regime="bearish"
        ),
    )
    evidence = [
        EvidenceItem(
            id="EV-FIN-001",
            source_name="Yahoo Finance",
            retrieved_at=now,
            evidence_type="financial_data",
            claim_type="FACT",
            claim="D/E 180",
            reliability=0.9,
            agent_name="FinancialAgent",
        ),
        EvidenceItem(
            id="EV-NEWS-001",
            source_name="Reuters",
            retrieved_at=now,
            evidence_type="news",
            claim_type="FACT",
            claim="Contract",
            reliability=0.8,
            agent_name="NewsAgent",
        ),
    ]

    risks, catalysts = RiskAgent().analyze(
        "Test Corp", "TEST", fin, news, tech, None, [], evidence
    )
    categories = {r.category for r in risks}
    assert {"financial", "market", "regulatory"}.issubset(categories)
    assert len(catalysts) == 1
    assert catalysts[0].category == "contract"


@pytest.mark.asyncio
async def test_confidence_scorer_and_thesis_agent() -> None:
    now = datetime.now(UTC)
    evidence = [
        EvidenceItem(
            id="EV-FIL-001",
            source_name="SEC EDGAR",
            source_date=now,
            retrieved_at=now,
            evidence_type="filing",
            claim_type="FACT",
            claim="10-K filed.",
            reliability=0.95,
            agent_name="EvidenceAgent",
        ),
        EvidenceItem(
            id="EV-FIN-001",
            source_name="Yahoo Finance",
            source_date=now,
            retrieved_at=now,
            evidence_type="calculated_metric",
            claim_type="CALCULATION",
            claim="YoY revenue +12%",
            reliability=0.9,
            agent_name="FinancialAgent",
        ),
    ]
    findings = [
        AgentFinding(
            id="f1",
            agent_name="FinancialAgent",
            claim_type="CALCULATION",
            statement="YoY revenue +12%",
            source_name="Yahoo Finance",
            confidence=0.9,
            evidence_ids=["EV-FIN-001"],
        ),
        AgentFinding(
            id="f2",
            agent_name="TechnicalAgent",
            claim_type="CALCULATION",
            statement="SMA-20 = 100",
            source_name="Yahoo Finance",
            confidence=0.9,
            evidence_ids=["EV-FIN-001"],
        ),
    ]
    completeness = CompletenessReport(
        is_complete=True,
        completed_agents=["financial", "news", "technical", "competitor"],
        completeness_ratio=1.0,
    )
    ev_summary = EvidenceSummary(
        total_items=2,
        average_reliability=0.925,
        findings_linked_count=2,
        ungrounded_findings_count=0,
    )
    contradictions = [
        Contradiction(
            id="CONTRA-001",
            contradiction_type="interpretation_disagreement",
            severity="medium",
            status="unresolved",
            title="Trend vs news",
            agent_a="TechnicalAgent",
            agent_b="NewsAgent",
            claim_a="Bearish",
            claim_b="Positive",
            evidence_ids=["EV-FIN-001"],
            explanation="Divergence",
            investigation_question="Why?",
        )
    ]

    breakdown = ConfidenceScorer().score(
        completeness=completeness,
        evidence=evidence,
        evidence_summary=ev_summary,
        all_findings=findings,
        financial_result=FinancialAnalysisResult(
            ticker="AAPL", company_name="Apple Inc.", summary="Ok", health_assessment="Ok"
        ),
        news_result=None,
        technical_result=None,
        competitor_result=None,
        contradictions=contradictions,
    )
    assert 0.0 <= breakdown.total_score <= 100.0
    assert len(breakdown.dimensions) == 6
    assert "NOT a probability of profit" in breakdown.disclaimer

    thesis = await ThesisAgent(llm_client=NoOpLLMClient()).synthesize(
        company_name="Apple Inc.",
        ticker="AAPL",
        research_horizon="long_term",
        financial_result=None,
        news_result=None,
        technical_result=None,
        competitor_result=None,
        evidence=evidence,
        all_findings=findings,
        contradictions=contradictions,
        bull_arguments=[],
        bear_arguments=[],
        judge_verdict=None,
        risks=[],
        catalysts=[],
    )
    assert "does not guarantee returns" in thesis.disclaimer
    assert len(thesis.calculation_highlights) == 2


def test_research_report_endpoint() -> None:
    now = datetime.now(UTC)
    bars = [
        PriceBar(
            date=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=i),
            open=100.0 + i * 0.4,
            high=101.0 + i * 0.4,
            low=99.0 + i * 0.4,
            close=100.5 + i * 0.4,
            volume=1_000_000.0,
        )
        for i in range(40)
    ]
    snapshot = CompanyDataSnapshot(
        query="RELIANCE.NS",
        profile=CompanyProfile(
            ticker="RELIANCE.NS",
            name="Reliance Industries Limited",
            currency="INR",
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
        market_data=MarketDataBundle(
            ticker="RELIANCE.NS",
            current_price=1327.1,
            currency="INR",
            financials=FinancialStatementSnapshot(
                period="TTM",
                revenue=9_500_000_000_000.0,
                operating_margin=0.14,
                free_cash_flow=400_000_000_000.0,
                revenue_growth=0.08,
                currency="INR",
            ),
            price_history=bars,
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
        news=[
            NewsArticleItem(
                title="Reliance quarterly earnings beat expectations",
                url="https://example.com/rel-1",
                source_name="Reuters",
                published_at=now,
                provider="NewsAPI",
                retrieved_at=now,
            )
        ],
        retrieved_at=now,
    )

    data_layer = AsyncMock()
    data_layer.get_company_snapshot.return_value = snapshot
    comp_lookup = AsyncMock()
    comp_lookup.get_company_profile.return_value = None

    orchestrator = ResearchOrchestrator(
        data_layer=data_layer,
        financial_agent=FinancialAgent(llm_client=NoOpLLMClient()),
        news_agent=NewsAgent(llm_client=NoOpLLMClient()),
        technical_agent=TechnicalAgent(llm_client=NoOpLLMClient()),
        competitor_agent=CompetitorAgent(
            lookup_provider=comp_lookup,
            market_provider=AsyncMock(),
            llm_client=NoOpLLMClient(),
        ),
        thesis_agent=ThesisAgent(llm_client=NoOpLLMClient()),
    )
    service = ResearchService(orchestrator=orchestrator)
    app.dependency_overrides[get_research_service] = lambda: service
    try:
        with TestClient(app) as client:
            created = client.post("/api/research", json={"query": "RELIANCE.NS"}).json()
            run_id = created["research_run_id"]
            rep_resp = client.get(f"/api/research/{run_id}/report")
            assert rep_resp.status_code == 200
            report = rep_resp.json()
            assert report["thesis"] is not None
            assert report["confidence"] is not None
            assert 0 <= report["confidence"]["total_score"] <= 100
            assert len(report["catalysts"]) >= 1
    finally:
        app.dependency_overrides.clear()
