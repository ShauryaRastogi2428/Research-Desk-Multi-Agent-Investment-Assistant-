from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.data_layer import (
    EarningsCandidate,
    FinancialStatementSnapshot,
    PastEarningsRecord,
)

ClaimType = Literal["FACT", "CALCULATION", "INTERPRETATION", "THESIS"]


class AgentFinding(BaseModel):
    """Structured finding emitted by a specialist agent."""

    id: str
    agent_name: str
    claim_type: ClaimType
    statement: str
    metric_name: str | None = None
    metric_value: float | str | None = None
    unit: str | None = None
    source_name: str
    source_url: str | None = None
    source_date: datetime | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_ids: list[str] = Field(default_factory=list)


class FinancialAnalysisResult(BaseModel):
    """Structured output of FinancialAgent."""

    ticker: str
    company_name: str
    summary: str
    health_assessment: str
    metrics: FinancialStatementSnapshot | None = None
    findings: list[AgentFinding] = Field(default_factory=list)
    missing_data: list[str] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)
    llm_used: bool = False


class NewsEventItem(BaseModel):
    """Classified news event separating source fact from interpretation."""

    title: str
    url: str
    source_name: str
    published_at: datetime | None = None
    event_type: Literal[
        "earnings",
        "contract",
        "product_launch",
        "regulatory",
        "m_and_a",
        "macro_industry",
        "governance",
        "general",
    ]
    affected_area: str
    direction: Literal["positive", "negative", "neutral", "mixed"]
    importance: Literal["high", "medium", "low"]
    fact_summary: str
    interpretation: str


class NewsAnalysisResult(BaseModel):
    """Structured output of NewsAgent."""

    ticker: str
    overall_sentiment: Literal["positive", "negative", "neutral", "mixed", "insufficient_data"]
    summary: str
    events: list[NewsEventItem] = Field(default_factory=list)
    findings: list[AgentFinding] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)
    llm_used: bool = False


class TechnicalIndicators(BaseModel):
    """Computed technical indicators from OHLCV price history."""

    as_of_date: datetime | None = None
    latest_close: float | None = None
    sma_20: float | None = None
    sma_50: float | None = None
    sma_200: float | None = None
    rsi_14: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    volatility_30d_annualized: float | None = None
    max_drawdown_pct: float | None = None
    avg_volume_20d: float | None = None
    latest_volume: float | None = None
    volume_ratio: float | None = None
    trend_regime: Literal["bullish", "bearish", "neutral", "insufficient_data"] = (
        "insufficient_data"
    )


class TechnicalAnalysisResult(BaseModel):
    """Structured output of TechnicalAgent."""

    ticker: str
    summary: str
    indicators: TechnicalIndicators
    findings: list[AgentFinding] = Field(default_factory=list)
    missing_data: list[str] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)
    llm_used: bool = False


class CompetitorComparisonItem(BaseModel):
    """Peer metrics retrieved from real market data."""

    ticker: str
    name: str
    market_cap: float | None = None
    revenue_growth: float | None = None
    profit_margin: float | None = None
    operating_margin: float | None = None
    pe_trailing: float | None = None
    source_name: str
    source_url: str | None = None


class CompetitorAnalysisResult(BaseModel):
    """Structured output of CompetitorAgent."""

    ticker: str
    sector: str | None = None
    industry: str | None = None
    peers: list[CompetitorComparisonItem] = Field(default_factory=list)
    summary: str
    findings: list[AgentFinding] = Field(default_factory=list)
    missing_data: list[str] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)
    llm_used: bool = False


EarningsStatus = Literal["verified", "partial", "unavailable", "conflicting"]


class EarningsAnalysisResult(BaseModel):
    """Structured output of EarningsIntelligenceAgent."""

    ticker: str
    company_name: str
    next_earnings_date: datetime | None = None
    earnings_window_start: datetime | None = None
    earnings_window_end: datetime | None = None
    is_estimated: bool | None = None
    status: EarningsStatus = "unavailable"
    status_reason: str = ""
    source_name: str = "Yahoo Finance (yfinance)"
    source_url: str | None = None
    retrieved_at: datetime | None = None
    eps_estimate: float | None = None
    revenue_estimate: float | None = None
    candidates: list[EarningsCandidate] = Field(default_factory=list)
    past_earnings: list[PastEarningsRecord] = Field(default_factory=list)
    summary: str = ""
    findings: list[AgentFinding] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)
    llm_used: bool = False
