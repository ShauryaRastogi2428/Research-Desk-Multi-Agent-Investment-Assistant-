import asyncio
import logging
from datetime import UTC, datetime

from app.core.config import get_settings
from app.data_sources.base import (
    CompanyLookupProvider,
    FilingsProvider,
    MarketDataProvider,
    NewsProvider,
)
from app.data_sources.news_provider import CompositeNewsProvider
from app.data_sources.sec_edgar_provider import SECEdgarProvider
from app.data_sources.yfinance_provider import YahooFinanceProvider
from app.schemas.data_layer import (
    CompanyDataSnapshot,
    CompanyProfile,
    CompanySearchResult,
    FilingItem,
    MarketDataBundle,
    NewsArticleItem,
)
from app.services.cache import CacheService

logger = logging.getLogger(__name__)


class CompanyNotFoundError(Exception):
    """Raised when a ticker or company query cannot be resolved to a real company."""


class DataLayerService:
    """Unified Phase 1 data-layer orchestrating lookup, market, news, filings, and caching."""

    def __init__(
        self,
        lookup_provider: CompanyLookupProvider | None = None,
        market_provider: MarketDataProvider | None = None,
        news_provider: NewsProvider | None = None,
        filings_provider: FilingsProvider | None = None,
        cache: CacheService | None = None,
    ) -> None:
        yf_provider = YahooFinanceProvider()
        self.lookup_provider = lookup_provider or yf_provider
        self.market_provider = market_provider or yf_provider
        self.news_provider = news_provider or CompositeNewsProvider()
        self.filings_provider = filings_provider or SECEdgarProvider()
        self.cache = cache or CacheService()
        self.settings = get_settings()

    async def search_companies(self, query: str, limit: int = 8) -> list[CompanySearchResult]:
        cleaned = query.strip()
        if not cleaned:
            return []

        cache_key = f"search:{cleaned.lower()}:{limit}"
        cached = await self.cache.get_json(cache_key)
        if cached is not None:
            return [CompanySearchResult.model_validate(item) for item in cached]

        results = await self.lookup_provider.search_companies(cleaned, limit=limit)
        if results:
            await self.cache.set_json(
                cache_key,
                [r.model_dump(mode="json") for r in results],
                ttl_seconds=self.settings.cache_ttl_company,
            )
        return results

    async def _resolve_profile(self, ticker_or_query: str) -> tuple[CompanyProfile, bool]:
        cleaned = ticker_or_query.strip()
        if not cleaned:
            raise CompanyNotFoundError("Empty ticker or company query.")

        looks_like_ticker = " " not in cleaned and len(cleaned) <= 16
        if looks_like_ticker:
            candidate_ticker = cleaned.upper()
            cache_key = f"company:{candidate_ticker}:profile"
            cached = await self.cache.get_json(cache_key)
            if cached is not None:
                return CompanyProfile.model_validate(cached), True

            profile = await self.lookup_provider.get_company_profile(candidate_ticker)
            if profile is not None:
                await self.cache.set_json(
                    cache_key,
                    profile.model_dump(mode="json"),
                    ttl_seconds=self.settings.cache_ttl_company,
                )
                return profile, False

        search_results = await self.search_companies(cleaned, limit=5)
        for result in search_results:
            profile = await self.lookup_provider.get_company_profile(result.ticker)
            if profile is not None:
                cache_key = f"company:{profile.ticker.upper()}:profile"
                await self.cache.set_json(
                    cache_key,
                    profile.model_dump(mode="json"),
                    ttl_seconds=self.settings.cache_ttl_company,
                )
                return profile, False

        if looks_like_ticker and "." not in cleaned:
            for suffix in (".NS", ".BO"):
                suffixed = f"{cleaned.upper()}{suffix}"
                profile = await self.lookup_provider.get_company_profile(suffixed)
                if profile is not None:
                    cache_key = f"company:{profile.ticker.upper()}:profile"
                    await self.cache.set_json(
                        cache_key,
                        profile.model_dump(mode="json"),
                        ttl_seconds=self.settings.cache_ttl_company,
                    )
                    return profile, False

        raise CompanyNotFoundError(f"Could not find company or ticker matching '{cleaned}'.")

    async def _get_market_data_cached(
        self, ticker: str, period: str
    ) -> tuple[MarketDataBundle, bool]:
        cache_key = f"company:{ticker.upper()}:market:{period}"
        cached = await self.cache.get_json(cache_key)
        if cached is not None:
            return MarketDataBundle.model_validate(cached), True

        bundle = await self.market_provider.get_market_data(ticker, period=period)
        await self.cache.set_json(
            cache_key,
            bundle.model_dump(mode="json"),
            ttl_seconds=self.settings.cache_ttl_market,
        )
        return bundle, False

    async def _get_news_cached(
        self, ticker: str, company_name: str | None, limit: int
    ) -> tuple[list[NewsArticleItem], bool]:
        cache_key = f"company:{ticker.upper()}:news:{limit}"
        cached = await self.cache.get_json(cache_key)
        if cached is not None:
            return [NewsArticleItem.model_validate(item) for item in cached], True

        articles = await self.news_provider.get_news(
            ticker=ticker, company_name=company_name, limit=limit
        )
        if articles:
            await self.cache.set_json(
                cache_key,
                [a.model_dump(mode="json") for a in articles],
                ttl_seconds=self.settings.cache_ttl_news,
            )
        return articles, False

    async def _get_filings_cached(
        self, ticker: str, limit: int = 8
    ) -> tuple[list[FilingItem], bool]:
        cache_key = f"company:{ticker.upper()}:filings:{limit}"
        cached = await self.cache.get_json(cache_key)
        if cached is not None:
            return [FilingItem.model_validate(item) for item in cached], True

        filings = await self.filings_provider.get_recent_filings(ticker=ticker, limit=limit)
        if filings:
            await self.cache.set_json(
                cache_key,
                [f.model_dump(mode="json") for f in filings],
                ttl_seconds=self.settings.cache_ttl_filings,
            )
        return filings, False

    async def get_company_news(
        self, ticker: str, company_name: str | None = None, limit: int = 15
    ) -> list[NewsArticleItem]:
        articles, _ = await self._get_news_cached(
            ticker=ticker.strip().upper(), company_name=company_name, limit=limit
        )
        return articles

    async def get_company_snapshot(
        self, ticker_or_query: str, period: str = "6mo", news_limit: int = 15
    ) -> CompanyDataSnapshot:
        profile, profile_hit = await self._resolve_profile(ticker_or_query)

        (
            (market_data, market_hit),
            (news, news_hit),
            (filings, filings_hit),
        ) = await asyncio.gather(
            self._get_market_data_cached(profile.ticker, period=period),
            self._get_news_cached(profile.ticker, company_name=profile.name, limit=news_limit),
            self._get_filings_cached(profile.ticker, limit=8),
        )

        warnings: list[str] = []
        if market_data.missing_fields:
            warnings.append(
                f"Missing market/financial fields: {', '.join(market_data.missing_fields)}"
            )
        if not news:
            warnings.append("No recent news articles retrieved from configured news providers.")
        if not filings:
            warnings.append(
                "No SEC EDGAR filings retrieved (normal for non-US tickers or when unavailable)."
            )

        return CompanyDataSnapshot(
            query=ticker_or_query,
            profile=profile,
            market_data=market_data,
            news=news,
            filings=filings,
            cache_hits={
                "profile": profile_hit,
                "market_data": market_hit,
                "news": news_hit,
                "filings": filings_hit,
            },
            warnings=warnings,
            retrieved_at=datetime.now(UTC),
        )
