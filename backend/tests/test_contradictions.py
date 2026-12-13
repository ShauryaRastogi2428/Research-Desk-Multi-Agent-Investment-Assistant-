from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.agents.competitor import CompetitorAgent
from app.agents.contradiction import ContradictionAgent
from app.agents.financial import FinancialAgent
from app.agents.news import NewsAgent
from app.agents.technical import TechnicalAgent
from app.api.routes.research import get_research_service
from app.graph.orchestrator import ResearchOrchestrator
from app.llm.openai_client import NoOpLLMClient
from app.main import app
from app.schemas.agents import (
    AgentFinding,
    FinancialAnalysisResult,
    NewsAnalysisResult,
    TechnicalAnalysisResult,
    TechnicalIndicators,
)
from app.schemas.data_layer import (
    CompanyDataSnapshot,
    CompanyProfile,
    FinancialStatementSnapshot,
    MarketDataBundle,
    NewsArticleItem,
    PriceBar,
)
from app.schemas.evidence import EvidenceItem
from app.services.research_service import ResearchService


@pytest.mark.asyncio
async def test_contradiction_agent_detects_narrative_technical_and_stale_conflicts() -> None:
    now = datetime.now(UTC)
    fin_res = FinancialAnalysisResult(
        ticker="TEST",
        company_name="Test Corp",
        summary="Revenue declined YoY.",
        health_assessment="Top-line contraction.",
        metrics=FinancialStatementSnapshot(period="TTM", revenue_growth=0.12),
    )
    news_res = NewsAnalysisResult(
        ticker="TEST",
        overall_sentiment="positive",
        summary="Headlines are upbeat.",
    )
    tech_res = TechnicalAnalysisResult(
        ticker="TEST",
        summary="Price is below 20-day and 50-day SMAs.",
        indicators=TechnicalIndicators(trend_regime="bearish"),
    )

    findings = [
        AgentFinding(
            id="fin-calc-rev-yoy",
            agent_name="FinancialAgent",
            claim_type="CALCULATION",
            statement="Annual revenue YoY change = -8.50%.",
            metric_name="annual_revenue_yoy_pct",
            metric_value=-8.5,
            unit="%",
            source_name="Yahoo Finance",
            confidence=0.9,
            evidence_ids=["EV-FIN-001"],
        ),
        AgentFinding(
            id="news-fact-1",
            agent_name="NewsAgent",
            claim_type="FACT",
            statement="Headline positive.",
            source_name="Reuters",
            confidence=0.8,
            evidence_ids=["EV-NEWS-001"],
        ),
        AgentFinding(
            id="tech-calc-sma",
            agent_name="TechnicalAgent",
            claim_type="CALCULATION",
            statement="Bearish trend.",
            source_name="Yahoo Finance",
            confidence=0.9,
            evidence_ids=["EV-TECH-001"],
        ),
    ]
    evidence = [
        EvidenceItem(
            id="EV-FIN-001",
            source_name="Yahoo Finance",
            retrieved_at=now,
            evidence_type="calculated_metric",
            claim_type="CALCULATION",
            claim="Annual revenue YoY change = -8.50%.",
            reliability=0.9,
            agent_name="FinancialAgent",
        ),
        EvidenceItem(
            id="EV-NEWS-001",
            source_name="Reuters",
            source_date=None,
            retrieved_at=now,
            evidence_type="news",
            claim_type="FACT",
            claim="Headline positive.",
            reliability=0.6,
            agent_name="NewsAgent",
        ),
        EvidenceItem(
            id="EV-TECH-001",
            source_name="Yahoo Finance",
            retrieved_at=now,
            evidence_type="calculated_metric",
            claim_type="CALCULATION",
            claim="Bearish trend.",
            reliability=0.9,
            agent_name="TechnicalAgent",
        ),
    ]

    agent = ContradictionAgent(llm_client=NoOpLLMClient())
    conflicts = await agent.detect(
        financial_result=fin_res,
        news_result=news_res,
        technical_result=tech_res,
        competitor_result=None,
        evidence=evidence,
        all_findings=findings,
    )

    types = {c.contradiction_type for c in conflicts}
    assert "narrative_vs_metric" in types
    assert "interpretation_disagreement" in types
    assert "numerical_conflict" in types
    assert "stale_vs_current_data" in types


def test_research_contradictions_endpoint() -> None:
    now = datetime.now(UTC)
    bars = [
        PriceBar(
            date=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=i),
            open=200.0 - i * 0.5,
            high=201.0 - i * 0.5,
            low=199.0 - i * 0.5,
            close=200.0 - i * 0.5,
            volume=1_000_000.0,
        )
        for i in range(40)
    ]
    snapshot = CompanyDataSnapshot(
        query="ACME",
        profile=CompanyProfile(
            ticker="ACME",
            name="Acme Corp",
            currency="USD",
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
        market_data=MarketDataBundle(
            ticker="ACME",
            current_price=180.0,
            currency="USD",
            financials=FinancialStatementSnapshot(
                period="TTM",
                revenue=1_000_000.0,
                operating_margin=0.1,
                currency="USD",
            ),
            annual_financials=[
                FinancialStatementSnapshot(period="2025-12-31", revenue=900_000.0),
                FinancialStatementSnapshot(period="2024-12-31", revenue=1_000_000.0),
            ],
            price_history=bars,
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
        news=[
            NewsArticleItem(
                title="Acme achieves record product growth",
                url="https://example.com/acme-1",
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
        contradiction_agent=ContradictionAgent(llm_client=NoOpLLMClient()),
    )
    service = ResearchService(orchestrator=orchestrator)
    app.dependency_overrides[get_research_service] = lambda: service
    try:
        with TestClient(app) as client:
            created = client.post("/api/research", json={"query": "ACME"}).json()
            run_id = created["research_run_id"]
            resp = client.get(f"/api/research/{run_id}/contradictions")
            assert resp.status_code == 200
            items = resp.json()
            assert len(items) >= 2
            assert any(c["contradiction_type"] == "narrative_vs_metric" for c in items)
    finally:
        app.dependency_overrides.clear()
