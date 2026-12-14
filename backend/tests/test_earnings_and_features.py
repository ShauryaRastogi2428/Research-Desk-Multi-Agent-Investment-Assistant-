from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.agents.competitor import CompetitorAgent
from app.agents.confidence import ConfidenceScorer
from app.agents.earnings import EarningsIntelligenceAgent
from app.agents.financial import FinancialAgent
from app.agents.news import NewsAgent
from app.agents.technical import TechnicalAgent
from app.api.routes.research import get_research_service
from app.graph.orchestrator import ResearchOrchestrator
from app.llm.openai_client import NoOpLLMClient
from app.main import app
from app.schemas.data_layer import (
    CompanyDataSnapshot,
    CompanyProfile,
    EarningsCalendarData,
    EarningsCandidate,
    FinancialStatementSnapshot,
    MarketDataBundle,
    NewsArticleItem,
    PastEarningsRecord,
    PriceBar,
)
from app.schemas.evidence import EvidenceItem, EvidenceSummary
from app.schemas.report import ResearchThesis, RiskItem
from app.schemas.research import CompletenessReport, ResearchState
from app.services.data_layer import compute_snapshot_freshness
from app.services.memory_service import ResearchMemoryService
from app.services.research_service import ResearchService


def _profile() -> CompanyProfile:
    return CompanyProfile(
        ticker="AAPL",
        name="Apple Inc.",
        exchange="NMS",
        sector="Technology",
        currency="USD",
        source_name="Yahoo Finance (yfinance)",
        source_url="https://finance.yahoo.com/quote/AAPL",
        retrieved_at=datetime.now(UTC),
    )


@pytest.mark.asyncio
async def test_earnings_agent_verified_status() -> None:
    now = datetime.now(UTC)
    future = now + timedelta(days=20)
    provider = AsyncMock()
    provider.get_earnings_calendar.return_value = EarningsCalendarData(
        ticker="AAPL",
        next_earnings_date=future,
        window_start=future,
        window_end=future,
        is_estimated=False,
        eps_estimate=2.15,
        candidates=[
            EarningsCandidate(
                source_name="Yahoo Finance Calendar",
                source_url="https://finance.yahoo.com/quote/AAPL",
                earnings_date=future,
                is_estimated=False,
                retrieved_at=now,
            ),
            EarningsCandidate(
                source_name="Yahoo Finance Quote Timestamp",
                source_url="https://finance.yahoo.com/quote/AAPL",
                earnings_date=future + timedelta(hours=6),
                is_estimated=False,
                retrieved_at=now,
            ),
        ],
        source_name="Yahoo Finance (yfinance)",
        source_url="https://finance.yahoo.com/quote/AAPL",
        retrieved_at=now,
    )

    res = await EarningsIntelligenceAgent(earnings_provider=provider).analyze(_profile())
    assert res.status == "verified"
    assert res.next_earnings_date is not None
    assert res.source_url == "https://finance.yahoo.com/quote/AAPL"
    assert any(f.metric_name == "next_earnings_date" for f in res.findings)


@pytest.mark.asyncio
async def test_earnings_agent_conflicting_and_partial_and_unavailable() -> None:
    now = datetime.now(UTC)
    d1 = now + timedelta(days=15)
    d2 = now + timedelta(days=25)

    conflict_provider = AsyncMock()
    conflict_provider.get_earnings_calendar.return_value = EarningsCalendarData(
        ticker="AAPL",
        next_earnings_date=d1,
        candidates=[
            EarningsCandidate(
                source_name="Source A",
                earnings_date=d1,
                retrieved_at=now,
            ),
            EarningsCandidate(
                source_name="Source B",
                earnings_date=d2,
                retrieved_at=now,
            ),
        ],
        source_name="Yahoo Finance (yfinance)",
        retrieved_at=now,
    )
    conflict_res = await EarningsIntelligenceAgent(earnings_provider=conflict_provider).analyze(
        _profile()
    )
    assert conflict_res.status == "conflicting"

    partial_provider = AsyncMock()
    partial_provider.get_earnings_calendar.return_value = EarningsCalendarData(
        ticker="AAPL",
        next_earnings_date=None,
        past_earnings=[PastEarningsRecord(earnings_date=now - timedelta(days=90), reported_eps=1.8)],
        source_name="Yahoo Finance (yfinance)",
        retrieved_at=now,
        malformed_fields=["calendar_earnings_date"],
    )
    partial_res = await EarningsIntelligenceAgent(earnings_provider=partial_provider).analyze(
        _profile()
    )
    assert partial_res.status == "partial"
    assert partial_res.next_earnings_date is None

    unavail_provider = AsyncMock()
    unavail_provider.get_earnings_calendar.side_effect = RuntimeError("Provider down")
    unavail_res = await EarningsIntelligenceAgent(earnings_provider=unavail_provider).analyze(
        _profile()
    )
    assert unavail_res.status == "unavailable"
    assert unavail_res.next_earnings_date is None


def test_data_freshness_indicator_classification() -> None:
    now = datetime.now(UTC)
    market = MarketDataBundle(
        ticker="AAPL",
        current_price=200.0,
        price_history=[
            PriceBar(
                date=now - timedelta(days=1),
                open=198.0,
                high=201.0,
                low=197.0,
                close=200.0,
            )
        ],
        source_name="Yahoo Finance",
        retrieved_at=now - timedelta(minutes=10),
    )
    news = [
        NewsArticleItem(
            title="Old news",
            url="https://example.com/old",
            source_name="Reuters",
            published_at=now - timedelta(days=20),
            provider="RSS",
            retrieved_at=now,
        )
    ]

    items = compute_snapshot_freshness(
        market_data=market,
        news=news,
        filings=[],
        earnings_calendar=None,
        reference_now=now,
    )
    by_key = {item.source_key: item for item in items}
    assert by_key["market_quote"].status == "fresh"
    assert by_key["price_history"].status == "fresh"
    assert by_key["news"].status == "stale"
    assert by_key["filings"].status == "unavailable"
    assert by_key["earnings"].status == "unavailable"
    assert by_key["filings"].timestamp is None


def test_confidence_and_change_detector_fields() -> None:
    now = datetime.now(UTC)
    conf = ConfidenceScorer().score(
        completeness=CompletenessReport(
            is_complete=True,
            completed_agents=["financial"],
            completeness_ratio=1.0,
        ),
        evidence=[
            EvidenceItem(
                id="EV-FIN-001",
                source_name="Yahoo Finance",
                retrieved_at=now,
                evidence_type="financial_data",
                claim_type="FACT",
                claim="Revenue 100",
                reliability=0.9,
                agent_name="FinancialAgent",
            )
        ],
        evidence_summary=EvidenceSummary(
            total_items=1,
            average_reliability=0.9,
            findings_linked_count=3,
            ungrounded_findings_count=1,
        ),
        all_findings=[],
        financial_result=None,
        news_result=None,
        technical_result=None,
        competitor_result=None,
        contradictions=[],
    )
    assert conf.evidence_coverage_pct == 75.0
    assert conf.contradiction_count == 0

    prev = ResearchState(
        research_run_id="run-1",
        user_query="AAPL",
        company_name="Apple Inc.",
        ticker="AAPL",
        status="completed",
        risks=[RiskItem(id="r1", category="market", severity="medium", title="Old risk", description="d", mitigant_or_watchpoint="m")],
        thesis=ResearchThesis(
            company_name="Apple Inc.",
            ticker="AAPL",
            research_horizon="long_term",
            executive_summary="s",
            thesis_statement="Old thesis",
        ),
        confidence=conf,
        created_at=now - timedelta(days=1),
    )
    curr = ResearchState(
        research_run_id="run-2",
        user_query="AAPL",
        company_name="Apple Inc.",
        ticker="AAPL",
        status="completed",
        risks=[RiskItem(id="r2", category="market", severity="high", title="New risk", description="d", mitigant_or_watchpoint="m")],
        thesis=ResearchThesis(
            company_name="Apple Inc.",
            ticker="AAPL",
            research_horizon="long_term",
            executive_summary="s",
            thesis_statement="Updated thesis",
        ),
        confidence=conf.model_copy(update={"total_score": 82.0}),
        created_at=now,
    )
    report = ResearchMemoryService(use_db=False).compare_runs(current=curr, previous=prev)
    assert report.has_previous_run is True
    assert report.previous_confidence_score == conf.total_score
    assert report.current_confidence_score == 82.0
    assert report.previous_thesis_statement == "Old thesis"
    assert report.current_thesis_statement == "Updated thesis"
    assert report.new_risks == ["New risk"]
    assert report.resolved_or_dropped_risks == ["Old risk"]


def test_earnings_endpoint_in_orchestrator_api() -> None:
    now = datetime.now(UTC)
    bars = [
        PriceBar(
            date=now - timedelta(days=30 - i),
            open=100.0 + i,
            high=101.0 + i,
            low=99.0 + i,
            close=100.5 + i,
            volume=1_000_000.0,
        )
        for i in range(30)
    ]
    snapshot = CompanyDataSnapshot(
        query="AAPL",
        profile=_profile(),
        market_data=MarketDataBundle(
            ticker="AAPL",
            current_price=200.0,
            financials=FinancialStatementSnapshot(period="TTM", revenue=100.0, net_income=20.0),
            price_history=bars,
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
        earnings_calendar=EarningsCalendarData(
            ticker="AAPL",
            next_earnings_date=now + timedelta(days=12),
            is_estimated=False,
            source_name="Yahoo Finance (yfinance)",
            source_url="https://finance.yahoo.com/quote/AAPL",
            retrieved_at=now,
        ),
        freshness=compute_snapshot_freshness(
            market_data=MarketDataBundle(
                ticker="AAPL",
                price_history=bars,
                source_name="Yahoo Finance",
                retrieved_at=now,
            ),
            news=[],
            filings=[],
            reference_now=now,
        ),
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
        earnings_agent=EarningsIntelligenceAgent(),
    )
    service = ResearchService(orchestrator=orchestrator)
    app.dependency_overrides[get_research_service] = lambda: service
    try:
        with TestClient(app) as client:
            res = client.post("/api/research", json={"query": "AAPL", "period": "6mo"})
            assert res.status_code == 200
            payload = res.json()
            run_id = payload["research_run_id"]
            assert payload["earnings_result"]["status"] == "verified"
            assert len(payload["data_freshness"]) == 5
            earn_resp = client.get(f"/api/research/{run_id}/earnings")
            assert earn_resp.status_code == 200
            assert earn_resp.json()["ticker"] == "AAPL"
    finally:
        app.dependency_overrides.clear()
