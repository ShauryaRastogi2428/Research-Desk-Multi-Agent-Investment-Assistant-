import asyncio
import logging
from datetime import UTC, datetime

from app.core.config import get_settings
from app.data_sources.base import (
    CompanyLookupProvider,
    EarningsDataProvider,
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
    DataFreshnessItem,
    EarningsCalendarData,
    FilingItem,
    MarketDataBundle,
    NewsArticleItem,
)
from app.services.cache import CacheService

logger = logging.getLogger(__name__)


class CompanyNotFoundError(Exception):
    """Raised when a ticker or company query cannot be resolved to a real company."""


def _normalize_dt(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def compute_snapshot_freshness(
    market_data: MarketDataBundle,
    news: list[NewsArticleItem],
    filings: list[FilingItem],
    earnings_calendar: EarningsCalendarData | None = None,
    reference_now: datetime | None = None,
) -> list[DataFreshnessItem]:
    """Compute real Fresh / Stale / Unavailable indicators from actual source timestamps."""
    now = reference_now or datetime.now(UTC)

    def _classify(
        source_key: str,
        label: str,
        ts: datetime | None,
        stale_after_seconds: int,
        missing_detail: str,
    ) -> DataFreshnessItem:
        norm_ts = _normalize_dt(ts)
        if norm_ts is None:
            return DataFreshnessItem(
                source_key=source_key,
                label=label,
                status="unavailable",
                timestamp=None,
                age_seconds=None,
                detail=missing_detail,
            )
        age = max(0, int((now - norm_ts).total_seconds()))
        status = "fresh" if age <= stale_after_seconds else "stale"
        if age < 60:
            age_label = f"{age}s ago"
        elif age < 3600:
            age_label = f"{age // 60}m ago"
        elif age < 86400:
            age_label = f"{age // 3600}h ago"
        else:
            age_label = f"{age // 86400}d ago"
        return DataFreshnessItem(
            source_key=source_key,
            label=label,
            status=status,
            timestamp=norm_ts,
            age_seconds=age,
            detail=f"Last updated {age_label}",
        )

    latest_bar_ts = (
        max((bar.date for bar in market_data.price_history), default=None)
        if market_data.price_history
        else None
    )
    latest_news_ts = max(
        (n.published_at for n in news if n.published_at is not None),
        default=None,
    )
    latest_filing_ts: datetime | None = None
    for f in filings:
        if f.filing_date:
            try:
                parsed = datetime.fromisoformat(f.filing_date)
                latest_filing_ts = parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed
                break
            except ValueError:
                continue
    if latest_filing_ts is None and filings:
        latest_filing_ts = filings[0].retrieved_at

    earnings_ts = earnings_calendar.retrieved_at if earnings_calendar else None
    if earnings_calendar and (
        earnings_calendar.next_earnings_date is None and not earnings_calendar.past_earnings
    ):
        earnings_ts = None

    return [
        _classify(
            "market_quote",
            "Market Quote",
            market_data.retrieved_at,
            stale_after_seconds=3600,
            missing_detail="Market quote timestamp unavailable",
        ),
        _classify(
            "price_history",
            "Price History",
            latest_bar_ts,
            stale_after_seconds=4 * 86400,
            missing_detail="Price bar history unavailable",
        ),
        _classify(
            "news",
            "News Feed",
            latest_news_ts,
            stale_after_seconds=7 * 86400,
            missing_detail="No dated news articles available",
        ),
        _classify(
            "filings",
            "Regulatory Filings",
            latest_filing_ts,
            stale_after_seconds=120 * 86400,
            missing_detail="No regulatory filings retrieved",
        ),
        _classify(
            "earnings",
            "Earnings Calendar",
            earnings_ts,
            stale_after_seconds=24 * 3600,
            missing_detail="Earnings calendar timestamp unavailable",
        ),
    ]


class DataLayerService:
    """Unified Phase 1 data-layer orchestrating lookup, market, news, filings, and caching."""

    def __init__(
        self,
        lookup_provider: CompanyLookupProvider | None = None,
        market_provider: MarketDataProvider | None = None,
        news_provider: NewsProvider | None = None,
        filings_provider: FilingsProvider | None = None,
        earnings_provider: EarningsDataProvider | None = None,
        cache: CacheService | None = None,
    ) -> None:
        yf_provider = YahooFinanceProvider()
        self.lookup_provider = lookup_provider or yf_provider
        self.market_provider = market_provider or yf_provider
        self.news_provider = news_provider or CompositeNewsProvider()
        self.filings_provider = filings_provider or SECEdgarProvider()
        self.earnings_provider = earnings_provider or (
            self.market_provider if isinstance(self.market_provider, EarningsDataProvider) else None
        )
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

    async def _get_earnings_cached(
        self, ticker: str
    ) -> tuple[EarningsCalendarData | None, bool]:
        if self.earnings_provider is None:
            return None, False
        cache_key = f"company:{ticker.upper()}:earnings"
        cached = await self.cache.get_json(cache_key)
        if cached is not None:
            return EarningsCalendarData.model_validate(cached), True

        try:
            cal = await self.earnings_provider.get_earnings_calendar(ticker)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Earnings calendar retrieval failed for %s: %s", ticker, exc)
            return None, False
        if cal is not None:
            await self.cache.set_json(
                cache_key,
                cal.model_dump(mode="json"),
                ttl_seconds=self.settings.cache_ttl_company,
            )
        return cal, False

    async def get_company_snapshot(
        self, ticker_or_query: str, period: str = "6mo", news_limit: int = 15
    ) -> CompanyDataSnapshot:
        profile, profile_hit = await self._resolve_profile(ticker_or_query)

        (
            (market_data, market_hit),
            (news, news_hit),
            (filings, filings_hit),
            (earnings_calendar, earnings_hit),
        ) = await asyncio.gather(
            self._get_market_data_cached(profile.ticker, period=period),
            self._get_news_cached(profile.ticker, company_name=profile.name, limit=news_limit),
            self._get_filings_cached(profile.ticker, limit=8),
            self._get_earnings_cached(profile.ticker),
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
        if earnings_calendar is not None and earnings_calendar.next_earnings_date is None:
            warnings.append("No upcoming earnings date returned by earnings calendar provider.")

        now = datetime.now(UTC)
        freshness = compute_snapshot_freshness(
            market_data=market_data,
            news=news,
            filings=filings,
            earnings_calendar=earnings_calendar,
            reference_now=now,
        )

        return CompanyDataSnapshot(
            query=ticker_or_query,
            profile=profile,
            market_data=market_data,
            news=news,
            filings=filings,
            earnings_calendar=earnings_calendar,
            freshness=freshness,
            cache_hits={
                "profile": profile_hit,
                "market_data": market_hit,
                "news": news_hit,
                "filings": filings_hit,
                "earnings": earnings_hit,
            },
            warnings=warnings,
            retrieved_at=now,
        )
