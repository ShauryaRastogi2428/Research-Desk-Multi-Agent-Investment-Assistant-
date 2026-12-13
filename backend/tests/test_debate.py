from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.agents.bear import BearAgent
from app.agents.bull import BullAgent
from app.agents.competitor import CompetitorAgent
from app.agents.financial import FinancialAgent
from app.agents.judge import JudgeAgent
from app.agents.news import NewsAgent
from app.agents.technical import TechnicalAgent
from app.api.routes.research import get_research_service
from app.graph.orchestrator import ResearchOrchestrator
from app.llm.openai_client import NoOpLLMClient
from app.main import app
from app.schemas.agents import (
    FinancialAnalysisResult,
    NewsAnalysisResult,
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
from app.schemas.debate import DebateArgument
from app.schemas.evidence import EvidenceItem
from app.services.research_service import ResearchService


@pytest.mark.asyncio
async def test_bull_bear_and_judge_agents_produce_grounded_debate() -> None:
    now = datetime.now(UTC)
    evidence = [
        EvidenceItem(
            id="EV-FIN-001",
            source_name="Yahoo Finance",
            retrieved_at=now,
            evidence_type="financial_data",
            claim_type="FACT",
            claim="Operating margin is 14.0% and free cash flow is positive.",
            reliability=0.90,
            agent_name="FinancialAgent",
        ),
        EvidenceItem(
            id="EV-NEWS-001",
            source_name="Reuters",
            retrieved_at=now,
            evidence_type="news",
            claim_type="FACT",
            claim="Company announced new retail expansion.",
            reliability=0.75,
            agent_name="NewsAgent",
        ),
        EvidenceItem(
            id="EV-TECH-001",
            source_name="Yahoo Finance",
            retrieved_at=now,
            evidence_type="calculated_metric",
            claim_type="CALCULATION",
            claim="Price is below SMA-20 and SMA-50.",
            reliability=0.90,
            agent_name="TechnicalAgent",
        ),
    ]
    fin_res = FinancialAnalysisResult(
        ticker="RELIANCE.NS",
        company_name="Reliance Industries",
        summary="Solid operating margins.",
        health_assessment="Positive FCF and manageable leverage.",
        metrics=FinancialStatementSnapshot(
            period="TTM",
            operating_margin=0.14,
            free_cash_flow=500_000_000_000.0,
            debt_to_equity=120.0,
            revenue_growth=0.09,
        ),
    )
    news_res = NewsAnalysisResult(
        ticker="RELIANCE.NS",
        overall_sentiment="positive",
        summary="Positive retail expansion coverage.",
    )
    tech_res = TechnicalAnalysisResult(
        ticker="RELIANCE.NS",
        summary="Bearish short-term technical trend.",
        indicators=TechnicalIndicators(trend_regime="bearish", max_drawdown_pct=-18.0),
    )
    contradictions = [
        Contradiction(
            id="CONTRA-001",
            contradiction_type="interpretation_disagreement",
            severity="medium",
            status="unresolved",
            title="Bearish technicals vs positive news",
            agent_a="TechnicalAgent",
            agent_b="NewsAgent",
            claim_a="Bearish trend",
            claim_b="Positive news",
            evidence_ids=["EV-TECH-001", "EV-NEWS-001"],
            explanation="Price momentum lags positive headlines.",
            investigation_question="Is the market discounting retail expansion?",
        )
    ]

    bull_agent = BullAgent(llm_client=NoOpLLMClient())
    bear_agent = BearAgent(llm_client=NoOpLLMClient())
    judge_agent = JudgeAgent(llm_client=NoOpLLMClient())

    bull_args = await bull_agent.build_case(
        "Reliance Industries", "RELIANCE.NS", fin_res, news_res, tech_res, None, evidence
    )
    bear_args = await bear_agent.build_case(
        "Reliance Industries",
        "RELIANCE.NS",
        fin_res,
        news_res,
        tech_res,
        None,
        contradictions,
        evidence,
    )
    verdict = await judge_agent.adjudicate(
        "Reliance Industries", "RELIANCE.NS", bull_args, bear_args, contradictions, evidence
    )

    assert len(bull_args) >= 2
    assert all(arg.assumptions for arg in bull_args)
    assert len(bear_args) >= 2
    assert any(arg.risk_nature in ("structural", "temporary", "uncertain") for arg in bear_args)
    assert verdict.stronger_side in ("bull", "bear", "balanced")
    assert len(verdict.unresolved_issues) == 1


@pytest.mark.asyncio
async def test_judge_flags_unsupported_claims_and_insufficient_evidence() -> None:
    judge = JudgeAgent(llm_client=NoOpLLMClient())
    bull = [
        DebateArgument(
            id="BULL-001",
            side="bull",
            rank=1,
            title="Uncited claim",
            claim="Stock will double.",
            evidence_ids=[],
            assumptions=["None"],
            strength=0.9,
        )
    ]
    verdict = await judge.adjudicate("Test", "TEST", bull, [], [], [])
    assert verdict.stronger_side == "insufficient_evidence"
    assert len(verdict.unsupported_or_weak_claims) == 1


def test_research_debate_endpoint() -> None:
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
                title="Reliance posts strong retail growth",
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
        bull_agent=BullAgent(llm_client=NoOpLLMClient()),
        bear_agent=BearAgent(llm_client=NoOpLLMClient()),
        judge_agent=JudgeAgent(llm_client=NoOpLLMClient()),
    )
    service = ResearchService(orchestrator=orchestrator)
    app.dependency_overrides[get_research_service] = lambda: service
    try:
        with TestClient(app) as client:
            created = client.post("/api/research", json={"query": "RELIANCE.NS"}).json()
            run_id = created["research_run_id"]
            debate_resp = client.get(f"/api/research/{run_id}/debate")
            assert debate_resp.status_code == 200
            debate = debate_resp.json()
            assert len(debate["bull_arguments"]) >= 1
            assert len(debate["bear_arguments"]) >= 1
            assert debate["judge_verdict"] is not None
    finally:
        app.dependency_overrides.clear()
