from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.agents.competitor import CompetitorAgent
from app.agents.financial import FinancialAgent
from app.agents.news import NewsAgent
from app.agents.technical import TechnicalAgent
from app.agents.thesis import ThesisAgent
from app.api.routes.company import get_research_service as company_get_research_service
from app.api.routes.research import get_research_service as research_get_research_service
from app.graph.orchestrator import ResearchOrchestrator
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
from app.schemas.debate import JudgeVerdict
from app.schemas.evidence import EvidenceItem
from app.schemas.report import Catalyst, ConfidenceBreakdown, RiskItem
from app.schemas.research import ResearchState
from app.services.memory_service import ResearchMemoryService
from app.services.research_service import ResearchService


def _make_state(
    run_id: str,
    created_at: datetime,
    price: float,
    confidence_score: float,
    verdict_side: str,
    risk_titles: list[str],
    evidence_claims: list[str],
) -> ResearchState:
    return ResearchState(
        research_run_id=run_id,
        user_query="Analyse RELIANCE.NS",
        company_name="Reliance Industries Limited",
        ticker="RELIANCE.NS",
        status="completed",
        snapshot=CompanyDataSnapshot(
            query="RELIANCE.NS",
            profile=CompanyProfile(
                ticker="RELIANCE.NS",
                name="Reliance Industries Limited",
                currency="INR",
                source_name="Yahoo Finance (yfinance)",
                retrieved_at=created_at,
            ),
            market_data=MarketDataBundle(
                ticker="RELIANCE.NS",
                current_price=price,
                currency="INR",
                financials=FinancialStatementSnapshot(
                    period="TTM", revenue=9_000_000_000_000.0, currency="INR"
                ),
                source_name="Yahoo Finance (yfinance)",
                retrieved_at=created_at,
            ),
            retrieved_at=created_at,
        ),
        evidence=[
            EvidenceItem(
                id=f"EV-{idx}",
                source_name="Yahoo Finance",
                retrieved_at=created_at,
                evidence_type="financial_data",
                claim_type="FACT",
                claim=claim,
                reliability=0.9,
                agent_name="FinancialAgent",
            )
            for idx, claim in enumerate(evidence_claims, start=1)
        ],
        risks=[
            RiskItem(
                id=f"R-{idx}",
                category="business",
                severity="medium",
                title=title,
                description=title,
                mitigant_or_watchpoint="Monitor",
            )
            for idx, title in enumerate(risk_titles, start=1)
        ],
        catalysts=[
            Catalyst(
                id="CAT-1",
                category="earnings",
                title="Q3 results",
                description="Upcoming earnings",
                expected_timeframe="Near term",
            )
        ],
        judge_verdict=JudgeVerdict(
            stronger_side=verdict_side,  # type: ignore[arg-type]
            summary="Verdict",
            bull_evidence_score=0.7,
            bear_evidence_score=0.6,
            uncertainty_preserved="Uncertainty remains.",
        ),
        confidence=ConfidenceBreakdown(total_score=confidence_score),
        created_at=created_at,
        completed_at=created_at,
    )


@pytest.mark.asyncio
async def test_memory_service_compares_runs_and_detects_material_changes() -> None:
    mem = ResearchMemoryService(use_db=False)
    t1 = datetime(2026, 11, 1, tzinfo=UTC)
    t2 = datetime(2026, 12, 1, tzinfo=UTC)

    run1 = _make_state(
        run_id="run-1",
        created_at=t1,
        price=1200.0,
        confidence_score=70.0,
        verdict_side="balanced",
        risk_titles=["Margin pressure"],
        evidence_claims=["Revenue is 9T INR."],
    )
    run2 = _make_state(
        run_id="run-2",
        created_at=t2,
        price=1350.0,  # +12.5% material
        confidence_score=78.0,  # +8.0 material
        verdict_side="bull",
        risk_titles=["Competitive pressure"],
        evidence_claims=["Revenue is 9T INR.", "Retail expansion announced."],
    )

    await mem.save_run(run1)
    await mem.save_run(run2)

    history = await mem.get_company_history("RELIANCE.NS")
    assert [h.research_run_id for h in history] == ["run-2", "run-1"]

    prev = await mem.get_previous_run(run2)
    assert prev is not None and prev.research_run_id == "run-1"

    changes = mem.compare_runs(run2, prev)
    assert changes.has_previous_run is True
    assert changes.verdict_shifted is True
    assert changes.confidence_delta == 8.0
    assert changes.new_risks == ["Competitive pressure"]
    assert changes.resolved_or_dropped_risks == ["Margin pressure"]
    assert changes.new_evidence_claims == ["Retail expansion announced."]
    price_delta = next(d for d in changes.metric_deltas if d.metric_name == "current_price")
    assert price_delta.material is True
    assert price_delta.delta_pct == 12.5


def test_history_and_changes_api_endpoints() -> None:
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

    def _snap(price: float, headline: str) -> CompanyDataSnapshot:
        return CompanyDataSnapshot(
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
                current_price=price,
                currency="INR",
                financials=FinancialStatementSnapshot(
                    period="TTM", revenue=9_500_000_000_000.0, currency="INR"
                ),
                price_history=bars,
                source_name="Yahoo Finance (yfinance)",
                retrieved_at=now,
            ),
            news=[
                NewsArticleItem(
                    title=headline,
                    url=f"https://example.com/{abs(hash(headline))}",
                    source_name="Reuters",
                    published_at=now,
                    provider="NewsAPI",
                    retrieved_at=now,
                )
            ],
            retrieved_at=now,
        )

    data_layer = AsyncMock()
    data_layer.get_company_snapshot.side_effect = [
        _snap(1200.0, "Reliance reports steady quarter"),
        _snap(1350.0, "Reliance signs major renewable contract"),
    ]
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
    service = ResearchService(
        orchestrator=orchestrator,
        memory=ResearchMemoryService(use_db=False),
    )
    app.dependency_overrides[research_get_research_service] = lambda: service
    app.dependency_overrides[company_get_research_service] = lambda: service
    try:
        with TestClient(app) as client:
            r1 = client.post("/api/research", json={"query": "RELIANCE.NS"}).json()
            r2 = client.post("/api/research", json={"query": "RELIANCE.NS"}).json()

            hist_resp = client.get("/api/company/RELIANCE.NS/history")
            assert hist_resp.status_code == 200
            assert len(hist_resp.json()) == 2

            c1 = client.get(f"/api/research/{r1['research_run_id']}/changes").json()
            assert c1["has_previous_run"] is False

            c2 = client.get(f"/api/research/{r2['research_run_id']}/changes").json()
            assert c2["has_previous_run"] is True
            assert c2["previous_run_id"] == r1["research_run_id"]
    finally:
        app.dependency_overrides.clear()
