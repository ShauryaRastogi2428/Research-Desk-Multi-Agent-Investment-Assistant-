from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.agents.competitor import CompetitorAgent
from app.agents.financial import FinancialAgent
from app.agents.news import NewsAgent
from app.agents.technical import TechnicalAgent
from app.api.routes.research import get_research_service
from app.graph.orchestrator import ResearchOrchestrator, extract_target_query
from app.llm.openai_client import NoOpLLMClient
from app.main import app
from app.schemas.data_layer import (
    CompanyDataSnapshot,
    CompanyProfile,
    FinancialStatementSnapshot,
    MarketDataBundle,
    NewsArticleItem,
    PriceBar,
)
from app.services.data_layer import CompanyNotFoundError
from app.services.research_service import ResearchService


def _sample_snapshot() -> CompanyDataSnapshot:
    now = datetime.now(UTC)
    bars = [
        PriceBar(
            date=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=i),
            open=100.0 + i * 0.4,
            high=101.0 + i * 0.4,
            low=99.0 + i * 0.4,
            close=100.5 + i * 0.4,
            volume=1_200_000.0,
        )
        for i in range(45)
    ]
    return CompanyDataSnapshot(
        query="Reliance Industries",
        profile=CompanyProfile(
            ticker="RELIANCE.NS",
            name="Reliance Industries Limited",
            exchange="NSI",
            sector="Energy",
            currency="INR",
            market_cap=17_000_000_000_000.0,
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
                net_income=750_000_000_000.0,
                operating_margin=0.14,
                pe_trailing=24.0,
                currency="INR",
            ),
            price_history=bars,
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
        news=[
            NewsArticleItem(
                title="Reliance quarterly profit rises on retail and telecom growth",
                url="https://example.com/news/1",
                source_name="Reuters",
                published_at=now,
                provider="NewsAPI",
                retrieved_at=now,
            )
        ],
        retrieved_at=now,
    )


def test_extract_target_query() -> None:
    assert (
        extract_target_query(
            "Analyse Reliance Industries for a long-term research view. Identify risks."
        )
        == "Reliance Industries"
    )
    assert extract_target_query("Check Apple", explicit_ticker="AAPL") == "AAPL"
    assert extract_target_query("MSFT") == "MSFT"


@pytest.mark.asyncio
async def test_orchestrator_runs_all_agents_in_parallel() -> None:
    snapshot = _sample_snapshot()
    data_layer = AsyncMock()
    data_layer.get_company_snapshot.return_value = snapshot

    comp_lookup = AsyncMock()
    comp_lookup.get_company_profile.return_value = None
    comp_market = AsyncMock()

    orchestrator = ResearchOrchestrator(
        data_layer=data_layer,
        financial_agent=FinancialAgent(llm_client=NoOpLLMClient()),
        news_agent=NewsAgent(llm_client=NoOpLLMClient()),
        technical_agent=TechnicalAgent(llm_client=NoOpLLMClient()),
        competitor_agent=CompetitorAgent(
            lookup_provider=comp_lookup,
            market_provider=comp_market,
            llm_client=NoOpLLMClient(),
        ),
    )

    state = await orchestrator.run(
        "Analyse Reliance Industries for a long-term research view."
    )

    assert state.status == "completed"
    assert state.ticker == "RELIANCE.NS"
    assert state.plan is not None
    assert state.plan.research_horizon == "long_term"
    assert state.completeness is not None
    assert state.completeness.is_complete is True
    assert state.completeness.completeness_ratio == 1.0
    assert len(state.financial_findings) > 0
    assert len(state.news_findings) > 0
    assert len(state.technical_findings) > 0


@pytest.mark.asyncio
async def test_orchestrator_handles_partial_agent_failure() -> None:
    snapshot = _sample_snapshot()
    data_layer = AsyncMock()
    data_layer.get_company_snapshot.return_value = snapshot

    failing_news = AsyncMock()
    failing_news.analyze.side_effect = RuntimeError("News model timeout")

    comp_lookup = AsyncMock()
    comp_lookup.get_company_profile.return_value = None

    orchestrator = ResearchOrchestrator(
        data_layer=data_layer,
        financial_agent=FinancialAgent(llm_client=NoOpLLMClient()),
        news_agent=failing_news,
        technical_agent=TechnicalAgent(llm_client=NoOpLLMClient()),
        competitor_agent=CompetitorAgent(
            lookup_provider=comp_lookup,
            market_provider=AsyncMock(),
            llm_client=NoOpLLMClient(),
        ),
    )

    state = await orchestrator.run("Analyse Reliance Industries")

    assert state.status == "partial"
    assert state.completeness is not None
    assert state.completeness.is_complete is False
    assert "news" in state.completeness.failed_agents
    assert state.agent_statuses["news"].status == "failed"
    assert state.financial_result is not None
    assert state.technical_result is not None


@pytest.mark.asyncio
async def test_orchestrator_handles_unknown_company() -> None:
    data_layer = AsyncMock()
    data_layer.get_company_snapshot.side_effect = CompanyNotFoundError("Unknown ticker")

    orchestrator = ResearchOrchestrator(data_layer=data_layer)
    state = await orchestrator.run("UNKNOWN_CORP_XYZ")

    assert state.status == "failed"
    assert state.completeness is not None
    assert state.completeness.is_complete is False
    assert any("Unknown ticker" in err for err in state.errors)


def test_research_api_endpoints() -> None:
    snapshot = _sample_snapshot()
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
    )
    service = ResearchService(orchestrator=orchestrator)
    app.dependency_overrides[get_research_service] = lambda: service
    try:
        with TestClient(app) as client:
            create_resp = client.post(
                "/api/research",
                json={"query": "Analyse Reliance Industries", "period": "6mo"},
            )
            assert create_resp.status_code == 200
            created = create_resp.json()
            run_id = created["research_run_id"]
            assert created["status"] == "completed"

            get_resp = client.get(f"/api/research/{run_id}")
            assert get_resp.status_code == 200
            assert get_resp.json()["ticker"] == "RELIANCE.NS"

            status_resp = client.get(f"/api/research/{run_id}/status")
            assert status_resp.status_code == 200
            assert status_resp.json()["completeness"]["is_complete"] is True

            missing_resp = client.get("/api/research/non-existent-id")
            assert missing_resp.status_code == 404
    finally:
        app.dependency_overrides.clear()
