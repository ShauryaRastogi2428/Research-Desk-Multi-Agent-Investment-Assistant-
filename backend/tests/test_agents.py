from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from app.agents.competitor import CompetitorAgent
from app.agents.financial import FinancialAgent
from app.agents.news import NewsAgent
from app.agents.technical import TechnicalAgent
from app.llm.openai_client import NoOpLLMClient
from app.schemas.data_layer import (
    CompanyProfile,
    FinancialStatementSnapshot,
    MarketDataBundle,
    NewsArticleItem,
    PriceBar,
)


def _profile(
    ticker: str = "RELIANCE.NS", name: str = "Reliance Industries Limited"
) -> CompanyProfile:
    return CompanyProfile(
        ticker=ticker,
        name=name,
        exchange="NSI",
        sector="Energy",
        industry="Oil & Gas Refining & Marketing",
        currency="INR",
        market_cap=17_000_000_000_000.0,
        source_name="Yahoo Finance (yfinance)",
        source_url=f"https://finance.yahoo.com/quote/{ticker}",
        retrieved_at=datetime.now(UTC),
    )


def _price_bars(count: int = 60, start_price: float = 100.0, step: float = 0.5) -> list[PriceBar]:
    base = datetime(2026, 1, 1, tzinfo=UTC)
    bars: list[PriceBar] = []
    for i in range(count):
        close = start_price + i * step + (1.0 if i % 3 == 0 else -0.3)
        bars.append(
            PriceBar(
                date=base + timedelta(days=i),
                open=close - 0.5,
                high=close + 1.0,
                low=close - 1.0,
                close=close,
                volume=1_000_000.0 + i * 5000.0,
            )
        )
    return bars


@pytest.mark.asyncio
async def test_financial_agent_computes_yoy_and_preserves_missing_fields() -> None:
    now = datetime.now(UTC)
    market = MarketDataBundle(
        ticker="RELIANCE.NS",
        current_price=1327.1,
        currency="INR",
        financials=FinancialStatementSnapshot(
            period="TTM / Latest Quote",
            revenue=9_500_000_000_000.0,
            net_income=750_000_000_000.0,
            operating_margin=0.14,
            profit_margin=0.08,
            total_debt=3_000_000_000_000.0,
            total_cash=1_500_000_000_000.0,
            debt_to_equity=42.5,
            free_cash_flow=None,
            pe_trailing=24.0,
            currency="INR",
        ),
        annual_financials=[
            FinancialStatementSnapshot(
                period="2025-03-31",
                revenue=9_000_000_000_000.0,
                net_income=700_000_000_000.0,
            ),
            FinancialStatementSnapshot(
                period="2024-03-31",
                revenue=8_000_000_000_000.0,
                net_income=600_000_000_000.0,
            ),
        ],
        missing_fields=["free_cash_flow"],
        source_name="Yahoo Finance (yfinance)",
        source_url="https://finance.yahoo.com/quote/RELIANCE.NS",
        retrieved_at=now,
    )

    agent = FinancialAgent(llm_client=NoOpLLMClient())
    result = await agent.analyze(_profile(), market)

    assert result.ticker == "RELIANCE.NS"
    assert result.llm_used is False
    assert "free_cash_flow" in result.missing_data
    claim_types = {f.claim_type for f in result.findings}
    assert {"FACT", "CALCULATION", "INTERPRETATION"}.issubset(claim_types)
    yoy_finding = next(f for f in result.findings if f.metric_name == "annual_revenue_yoy_pct")
    assert yoy_finding.metric_value == 12.5


@pytest.mark.asyncio
async def test_technical_agent_computes_indicators_and_handles_short_history() -> None:
    now = datetime.now(UTC)
    market_full = MarketDataBundle(
        ticker="RELIANCE.NS",
        currency="INR",
        price_history=_price_bars(count=65),
        source_name="Yahoo Finance (yfinance)",
        retrieved_at=now,
    )

    agent = TechnicalAgent(llm_client=NoOpLLMClient())
    result = await agent.analyze(market_full)

    assert result.indicators.sma_20 is not None
    assert result.indicators.sma_50 is not None
    assert result.indicators.sma_200 is None
    assert result.indicators.rsi_14 is not None
    assert result.indicators.macd is not None
    assert result.indicators.volatility_30d_annualized is not None
    assert result.indicators.trend_regime == "bullish"
    assert any("sma_200" in m for m in result.missing_data)

    market_short = MarketDataBundle(
        ticker="RELIANCE.NS",
        currency="INR",
        price_history=_price_bars(count=5),
        source_name="Yahoo Finance (yfinance)",
        retrieved_at=now,
    )
    short_res = await agent.analyze(market_short)
    assert short_res.indicators.trend_regime == "insufficient_data"


@pytest.mark.asyncio
async def test_news_agent_classifies_events_and_handles_empty() -> None:
    now = datetime.now(UTC)
    articles = [
        NewsArticleItem(
            title="Reliance posts record quarterly profit on telecom growth",
            url="https://example.com/news/1",
            source_name="Reuters",
            published_at=now,
            provider="NewsAPI",
            retrieved_at=now,
        ),
        NewsArticleItem(
            title="Regulator reviews refining sector tariff proposal",
            url="https://example.com/news/2",
            source_name="Bloomberg",
            published_at=now,
            provider="Google News RSS",
            retrieved_at=now,
        ),
    ]

    agent = NewsAgent(llm_client=NoOpLLMClient())
    result = await agent.analyze("RELIANCE.NS", "Reliance Industries Limited", articles)

    assert result.overall_sentiment == "positive"
    assert len(result.events) == 2
    assert result.events[0].event_type == "earnings"
    assert result.events[1].event_type == "regulatory"
    assert any(f.claim_type == "FACT" for f in result.findings)
    assert any(f.claim_type == "INTERPRETATION" for f in result.findings)

    empty_res = await agent.analyze("RELIANCE.NS", "Reliance Industries Limited", [])
    assert empty_res.overall_sentiment == "insufficient_data"


@pytest.mark.asyncio
async def test_competitor_agent_compares_real_peers() -> None:
    now = datetime.now(UTC)
    target_profile = _profile("AAPL", "Apple Inc.")
    target_market = MarketDataBundle(
        ticker="AAPL",
        market_cap=3_400_000_000_000.0,
        financials=FinancialStatementSnapshot(
            period="TTM",
            pe_trailing=32.0,
            operating_margin=0.31,
            revenue_growth=0.06,
        ),
        source_name="Yahoo Finance (yfinance)",
        retrieved_at=now,
    )

    lookup = AsyncMock()
    lookup.get_company_profile.side_effect = [
        _profile("MSFT", "Microsoft Corporation"),
        _profile("GOOGL", "Alphabet Inc."),
        _profile("AMZN", "Amazon.com, Inc."),
    ]
    market = AsyncMock()
    market.get_market_data.side_effect = [
        MarketDataBundle(
            ticker="MSFT",
            market_cap=3_100_000_000_000.0,
            financials=FinancialStatementSnapshot(
                period="TTM", pe_trailing=35.0, operating_margin=0.44, revenue_growth=0.15
            ),
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
        MarketDataBundle(
            ticker="GOOGL",
            market_cap=2_100_000_000_000.0,
            financials=FinancialStatementSnapshot(
                period="TTM", pe_trailing=24.0, operating_margin=0.32, revenue_growth=0.13
            ),
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
        MarketDataBundle(
            ticker="AMZN",
            market_cap=2_000_000_000_000.0,
            financials=FinancialStatementSnapshot(
                period="TTM", pe_trailing=40.0, operating_margin=0.10, revenue_growth=0.11
            ),
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
    ]

    agent = CompetitorAgent(
        lookup_provider=lookup,
        market_provider=market,
        llm_client=NoOpLLMClient(),
    )
    result = await agent.analyze(target_profile, target_market)

    assert len(result.peers) == 3
    assert any(
        f.claim_type == "CALCULATION" and f.metric_name == "peer_median_pe"
        for f in result.findings
    )
