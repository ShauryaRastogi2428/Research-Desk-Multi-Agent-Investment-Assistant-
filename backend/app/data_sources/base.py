from abc import ABC, abstractmethod

from app.schemas.data_layer import (
    CompanyProfile,
    CompanySearchResult,
    EarningsCalendarData,
    FilingItem,
    MarketDataBundle,
    NewsArticleItem,
)


class CompanyLookupProvider(ABC):
    """Abstraction for searching companies and fetching company profiles."""

    @abstractmethod
    async def search_companies(self, query: str, limit: int = 8) -> list[CompanySearchResult]:
        """Search for matching companies or tickers."""

    @abstractmethod
    async def get_company_profile(self, ticker: str) -> CompanyProfile | None:
        """Fetch normalized company profile for a ticker."""


class MarketDataProvider(ABC):
    """Abstraction for market quotes, price history, and financial statements."""

    @abstractmethod
    async def get_market_data(self, ticker: str, period: str = "6mo") -> MarketDataBundle:
        """Fetch structured market data and financial statements for a ticker."""


class NewsProvider(ABC):
    """Abstraction for retrieving recent company news articles."""

    @abstractmethod
    async def get_news(
        self, ticker: str, company_name: str | None = None, limit: int = 15
    ) -> list[NewsArticleItem]:
        """Fetch recent news articles for a company/ticker."""


class FilingsProvider(ABC):
    """Abstraction for retrieving official company regulatory filings."""

    @abstractmethod
    async def get_recent_filings(self, ticker: str, limit: int = 10) -> list[FilingItem]:
        """Fetch recent regulatory filings for a ticker."""


class EarningsDataProvider(ABC):
    """Abstraction for retrieving upcoming and historical earnings calendar data."""

    @abstractmethod
    async def get_earnings_calendar(self, ticker: str) -> EarningsCalendarData | None:
        """Fetch earnings dates and estimates for a ticker without fabricating dates."""
