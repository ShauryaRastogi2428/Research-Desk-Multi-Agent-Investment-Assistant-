from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.agents.competitor import CompetitorAgent
from app.agents.evidence import EvidenceAgent
from app.agents.financial import FinancialAgent
from app.agents.news import NewsAgent
from app.agents.technical import TechnicalAgent
from app.api.routes.research import get_research_service
from app.graph.orchestrator import ResearchOrchestrator
from app.llm.openai_client import NoOpLLMClient
from app.main import app
from app.schemas.agents import AgentFinding
from app.schemas.data_layer import (
    CompanyDataSnapshot,
    CompanyProfile,
    FilingItem,
    FinancialStatementSnapshot,
    MarketDataBundle,
    NewsArticleItem,
    PriceBar,
)
from app.services.research_service import ResearchService


def _snapshot_with_filings() -> CompanyDataSnapshot:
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
    return CompanyDataSnapshot(
        query="AAPL",
        profile=CompanyProfile(
            ticker="AAPL",
            name="Apple Inc.",
            currency="USD",
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
        market_data=MarketDataBundle(
            ticker="AAPL",
            current_price=225.0,
            currency="USD",
            financials=FinancialStatementSnapshot(
                period="TTM",
                revenue=390_000_000_000.0,
                net_income=95_000_000_000.0,
                operating_margin=0.31,
                currency="USD",
            ),
            price_history=bars,
            source_name="Yahoo Finance (yfinance)",
            source_url="https://finance.yahoo.com/quote/AAPL",
            retrieved_at=now,
        ),
        news=[
            NewsArticleItem(
                title="Apple announces quarterly results",
                url="https://example.com/aapl-1",
                source_name="Reuters",
                published_at=now,
                provider="NewsAPI",
                retrieved_at=now,
            )
        ],
        filings=[
            FilingItem(
                form_type="10-K",
                filing_date="2025-11-01",
                accession_number="0000320193-25-000100",
                document_url="https://www.sec.gov/Archives/edgar/data/320193/aapl10k.htm",
                description="Annual report",
                source_name="SEC EDGAR",
                retrieved_at=now,
            )
        ],
        retrieved_at=now,
    )


def test_evidence_agent_normalizes_dedups_and_links_interpretations() -> None:
    now = datetime.now(UTC)
    agent = EvidenceAgent()
    fin_findings = [
        AgentFinding(
            id="fin-fact-1",
            agent_name="FinancialAgent",
            claim_type="FACT",
            statement="Trailing revenue is 390B USD.",
            metric_name="revenue",
            metric_value=390_000_000_000.0,
            unit="USD",
            source_name="Yahoo Finance (yfinance)",
            source_url="https://finance.yahoo.com/quote/AAPL",
            source_date=now,
            confidence=0.9,
        ),
        AgentFinding(
            id="fin-fact-dup",
            agent_name="FinancialAgent",
            claim_type="FACT",
            statement="Trailing revenue is 390B USD.",
            source_name="Yahoo Finance (yfinance)",
            source_url="https://finance.yahoo.com/quote/AAPL",
            source_date=now,
            confidence=0.9,
        ),
        AgentFinding(
            id="fin-interp-1",
            agent_name="FinancialAgent",
            claim_type="INTERPRETATION",
            statement="Revenue scale supports strong operating leverage.",
            source_name="Yahoo Finance (yfinance)",
            confidence=0.7,
        ),
    ]

    result = agent.normalize(
        snapshot=_snapshot_with_filings(),
        financial_findings=fin_findings,
        news_findings=[],
        technical_findings=[],
        competitor_findings=[],
    )

    # 1 filing + 1 deduplicated financial fact = 2 evidence items
    assert result.summary.total_items == 2
    assert result.summary.by_evidence_type["filing"] == 1
    assert result.summary.by_evidence_type["financial_data"] == 1
    assert result.summary.ungrounded_findings_count == 0
    # Interpretation is linked to the supporting financial fact evidence ID
    interp = next(f for f in result.financial_findings if f.id == "fin-interp-1")
    assert interp.evidence_ids == ["EV-FIN-001"]


def test_research_evidence_endpoint_returns_grounded_items() -> None:
    snapshot = _snapshot_with_filings()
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
            create_resp = client.post("/api/research", json={"query": "AAPL"})
            assert create_resp.status_code == 200
            run_id = create_resp.json()["research_run_id"]

            ev_resp = client.get(f"/api/research/{run_id}/evidence")
            assert ev_resp.status_code == 200
            payload = ev_resp.json()
            assert payload["summary"]["total_items"] > 0
            assert payload["summary"]["ungrounded_findings_count"] == 0
            assert any(item["evidence_type"] == "filing" for item in payload["evidence"])
    finally:
        app.dependency_overrides.clear()
