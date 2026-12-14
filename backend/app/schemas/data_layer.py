from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class CompanySearchResult(BaseModel):
    """Normalized result from company or ticker search."""

    ticker: str
    name: str
    exchange: str | None = None
    quote_type: str | None = None
    sector: str | None = None
    industry: str | None = None
    source_name: str


class CompanyProfile(BaseModel):
    """Normalized company profile metadata."""

    ticker: str
    name: str
    exchange: str | None = None
    sector: str | None = None
    industry: str | None = None
    currency: str | None = None
    country: str | None = None
    website: str | None = None
    description: str | None = None
    market_cap: float | None = None
    employees: int | None = None
    source_name: str
    source_url: str | None = None
    retrieved_at: datetime


class FinancialStatementSnapshot(BaseModel):
    """Structured financial metrics for a reporting period."""

    period: str
    revenue: float | None = None
    net_income: float | None = None
    gross_profit: float | None = None
    operating_income: float | None = None
    operating_margin: float | None = None
    profit_margin: float | None = None
    total_debt: float | None = None
    total_cash: float | None = None
    debt_to_equity: float | None = None
    free_cash_flow: float | None = None
    eps_trailing: float | None = None
    eps_forward: float | None = None
    pe_trailing: float | None = None
    pe_forward: float | None = None
    revenue_growth: float | None = None
    currency: str | None = None


class PriceBar(BaseModel):
    """Single OHLCV price bar."""

    date: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None


class MarketDataBundle(BaseModel):
    """Market quote, price history, and financial snapshot from a market provider."""

    ticker: str
    current_price: float | None = None
    previous_close: float | None = None
    day_change_percent: float | None = None
    fifty_two_week_high: float | None = None
    fifty_two_week_low: float | None = None
    market_cap: float | None = None
    currency: str | None = None
    financials: FinancialStatementSnapshot | None = None
    annual_financials: list[FinancialStatementSnapshot] = Field(default_factory=list)
    price_history: list[PriceBar] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    source_name: str
    source_url: str | None = None
    retrieved_at: datetime


class NewsArticleItem(BaseModel):
    """Normalized news article with source provenance."""

    title: str
    url: str
    source_name: str
    published_at: datetime | None = None
    summary: str | None = None
    provider: str
    retrieved_at: datetime


class FilingItem(BaseModel):
    """Public regulatory filing reference."""

    form_type: str
    filing_date: str | None = None
    accession_number: str
    document_url: str
    description: str | None = None
    source_name: str
    retrieved_at: datetime


class EarningsCandidate(BaseModel):
    """Single source observation for an upcoming or reported earnings date."""

    source_name: str
    source_url: str | None = None
    earnings_date: datetime | None = None
    window_start: datetime | None = None
    window_end: datetime | None = None
    is_estimated: bool | None = None
    retrieved_at: datetime


class PastEarningsRecord(BaseModel):
    """Historical reported earnings entry returned by provider."""

    earnings_date: datetime
    eps_estimate: float | None = None
    reported_eps: float | None = None
    surprise_pct: float | None = None


class EarningsCalendarData(BaseModel):
    """Raw earnings calendar data retrieved from market data providers."""

    ticker: str
    next_earnings_date: datetime | None = None
    window_start: datetime | None = None
    window_end: datetime | None = None
    is_estimated: bool | None = None
    eps_estimate: float | None = None
    revenue_estimate: float | None = None
    candidates: list[EarningsCandidate] = Field(default_factory=list)
    past_earnings: list[PastEarningsRecord] = Field(default_factory=list)
    source_name: str
    source_url: str | None = None
    retrieved_at: datetime
    malformed_fields: list[str] = Field(default_factory=list)


class DataFreshnessItem(BaseModel):
    """Freshness status for a single retrieved data source."""

    source_key: str
    label: str
    status: Literal["fresh", "stale", "unavailable"]
    timestamp: datetime | None = None
    age_seconds: int | None = None
    detail: str


class CompanyDataSnapshot(BaseModel):
    """Unified raw data bundle returned by the Phase 1 data layer."""

    query: str
    profile: CompanyProfile
    market_data: MarketDataBundle
    news: list[NewsArticleItem] = Field(default_factory=list)
    filings: list[FilingItem] = Field(default_factory=list)
    earnings_calendar: EarningsCalendarData | None = None
    freshness: list[DataFreshnessItem] = Field(default_factory=list)
    cache_hits: dict[str, bool] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    retrieved_at: datetime
