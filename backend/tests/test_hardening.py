import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from pydantic import BaseModel

from app.agents.contradiction import ContradictionAgent
from app.agents.financial import FinancialAgent
from app.agents.news import NewsAgent
from app.agents.technical import TechnicalAgent
from app.data_sources.news_provider import CompositeNewsProvider
from app.data_sources.sec_edgar_provider import SECEdgarProvider
from app.graph.orchestrator import ResearchOrchestrator
from app.llm.openai_client import NoOpLLMClient, OpenAILLMClient
from app.schemas.data_layer import (
    CompanyDataSnapshot,
    CompanyProfile,
    MarketDataBundle,
    NewsArticleItem,
)
from app.schemas.evidence import EvidenceItem
from app.services.data_layer import CompanyNotFoundError


class _SampleModel(BaseModel):
    summary: str
    score: int


@pytest.mark.asyncio
async def test_openai_client_handles_malformed_json_and_timeouts_with_retries() -> None:
    client = OpenAILLMClient(api_key="test-key", max_retries=1, timeout_seconds=1.0)

    # 1. Malformed JSON from model -> returns None gracefully
    bad_resp = MagicMock()
    bad_resp.status_code = 200
    bad_resp.raise_for_status = MagicMock()
    bad_resp.json.return_value = {"choices": [{"message": {"content": "{not-valid-json"}}]}

    mock_http = AsyncMock()
    mock_http.__aenter__.return_value = mock_http
    mock_http.post.return_value = bad_resp

    with patch("app.llm.openai_client.httpx.AsyncClient", return_value=mock_http):
        res = await client.generate_structured("sys", "usr", _SampleModel)
    assert res is None

    # 2. Timeout with retry -> exhausts retries and returns None gracefully
    mock_timeout = AsyncMock()
    mock_timeout.__aenter__.return_value = mock_timeout
    mock_timeout.post.side_effect = httpx.TimeoutException("timed out")

    with patch("app.llm.openai_client.httpx.AsyncClient", return_value=mock_timeout):
        res2 = await client.generate_structured("sys", "usr", _SampleModel)
    assert res2 is None
    assert mock_timeout.post.await_count == 2

    # 3. 503 then 200 recovery on retry
    err_503 = MagicMock()
    err_503.status_code = 503
    ok_resp = MagicMock()
    ok_resp.status_code = 200
    ok_resp.raise_for_status = MagicMock()
    ok_resp.json.return_value = {
        "choices": [{"message": {"content": json.dumps({"summary": "ok", "score": 90})}}]
    }
    mock_retry = AsyncMock()
    mock_retry.__aenter__.return_value = mock_retry
    mock_retry.post.side_effect = [err_503, ok_resp]

    with patch("app.llm.openai_client.httpx.AsyncClient", return_value=mock_retry):
        res3 = await client.generate_structured("sys", "usr", _SampleModel)
    assert res3 is not None and res3.score == 90


@pytest.mark.asyncio
async def test_news_and_edgar_providers_survive_api_failures() -> None:
    provider = CompositeNewsProvider()
    with (
        patch.object(provider, "_fetch_newsapi", new=AsyncMock(return_value=[])),
        patch.object(provider, "_fetch_yfinance_news", new=AsyncMock(return_value=[])),
        patch.object(provider, "_fetch_google_news_rss", new=AsyncMock(return_value=[])),
    ):
        articles = await provider.get_news("AAPL", "Apple Inc.")
    assert articles == []

    edgar = SECEdgarProvider()
    mock_http = AsyncMock()
    mock_http.__aenter__.return_value = mock_http
    mock_http.get.side_effect = httpx.ConnectError("SEC unreachable")
    with patch("app.data_sources.sec_edgar_provider.httpx.AsyncClient", return_value=mock_http):
        filings = await edgar.get_recent_filings("AAPL")
    assert filings == []


@pytest.mark.asyncio
async def test_missing_data_and_stale_data_never_fabricated() -> None:
    now = datetime.now(UTC)
    profile = CompanyProfile(
        ticker="MISSING",
        name="Missing Data Corp",
        source_name="Yahoo Finance (yfinance)",
        retrieved_at=now,
    )
    market = MarketDataBundle(
        ticker="MISSING",
        missing_fields=[
            "current_price",
            "market_cap",
            "revenue",
            "net_income",
            "operating_margin",
            "debt_to_equity",
            "free_cash_flow",
            "price_history",
        ],
        source_name="Yahoo Finance (yfinance)",
        retrieved_at=now,
    )

    fin_res = await FinancialAgent(llm_client=NoOpLLMClient()).analyze(profile, market)
    assert fin_res.findings == []
    assert "No structured financial metrics" in fin_res.summary

    tech_res = await TechnicalAgent(llm_client=NoOpLLMClient()).analyze(market)
    assert tech_res.indicators.trend_regime == "insufficient_data"

    stale_date = now - timedelta(days=90)
    stale_ev = [
        EvidenceItem(
            id="EV-NEWS-001",
            source_name="Old News",
            source_date=stale_date,
            retrieved_at=now,
            evidence_type="news",
            claim_type="FACT",
            claim="Old headline",
            reliability=0.7,
            agent_name="NewsAgent",
        )
    ]
    conflicts = await ContradictionAgent(llm_client=NoOpLLMClient()).detect(
        fin_res, None, tech_res, None, stale_ev, []
    )
    assert any(c.contradiction_type == "stale_vs_current_data" for c in conflicts)


@pytest.mark.asyncio
async def test_orchestrator_survives_model_failure_and_unsupported_ticker() -> None:
    # Unsupported ticker
    dl = AsyncMock()
    dl.get_company_snapshot.side_effect = CompanyNotFoundError("Unsupported ticker")
    orch = ResearchOrchestrator(data_layer=dl)
    failed_state = await orch.run("UNSUPPORTED_XYZ")
    assert failed_state.status == "failed"

    # Model/agent failure during debate or specialist run
    now = datetime.now(UTC)
    dl_ok = AsyncMock()
    dl_ok.get_company_snapshot.return_value = CompanyDataSnapshot(
        query="TEST",
        profile=CompanyProfile(
            ticker="TEST", name="Test Corp", source_name="Yahoo Finance", retrieved_at=now
        ),
        market_data=MarketDataBundle(
            ticker="TEST", current_price=100.0, source_name="Yahoo Finance", retrieved_at=now
        ),
        news=[
            NewsArticleItem(
                title="Test Corp announces update",
                url="https://example.com/t1",
                source_name="Reuters",
                provider="NewsAPI",
                retrieved_at=now,
            )
        ],
        retrieved_at=now,
    )
    broken_fin = AsyncMock()
    broken_fin.analyze.side_effect = RuntimeError("Model failure")

    comp_lookup = AsyncMock()
    comp_lookup.get_company_profile.return_value = None

    orch2 = ResearchOrchestrator(
        data_layer=dl_ok,
        financial_agent=broken_fin,
        news_agent=NewsAgent(llm_client=NoOpLLMClient()),
        technical_agent=TechnicalAgent(llm_client=NoOpLLMClient()),
        competitor_agent=AsyncMock(
            analyze=AsyncMock(side_effect=RuntimeError("No peers"))
        ),
    )
    partial_state = await orch2.run("TEST")
    assert partial_state.status == "partial"
    assert partial_state.confidence is not None
    assert partial_state.thesis is not None
