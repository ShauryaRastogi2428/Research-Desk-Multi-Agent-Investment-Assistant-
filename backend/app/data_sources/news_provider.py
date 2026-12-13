import asyncio
import email.utils
import logging
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from urllib.parse import quote_plus

import httpx
import yfinance as yf

from app.core.config import get_settings
from app.data_sources.base import NewsProvider
from app.schemas.data_layer import NewsArticleItem

logger = logging.getLogger(__name__)


def _parse_datetime(raw: str | int | float | None) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return datetime.fromtimestamp(raw, tz=UTC)
    text = str(raw).strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(text)
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except (TypeError, ValueError):
        return None


def _deduplicate_articles(articles: list[NewsArticleItem], limit: int) -> list[NewsArticleItem]:
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    deduped: list[NewsArticleItem] = []
    for article in articles:
        norm_url = article.url.strip().lower()
        norm_title = " ".join(article.title.lower().split())
        if not norm_url or not norm_title:
            continue
        if norm_url in seen_urls or norm_title in seen_titles:
            continue
        seen_urls.add(norm_url)
        seen_titles.add(norm_title)
        deduped.append(article)
        if len(deduped) >= limit:
            break
    return deduped


class CompositeNewsProvider(NewsProvider):
    """Fetches real news from NewsAPI (if configured), Yahoo Finance, and Google News RSS."""

    async def _fetch_newsapi(self, query: str, limit: int) -> list[NewsArticleItem]:
        settings = get_settings()
        if not settings.news_api_key:
            return []

        url = "https://newsapi.org/v2/everything"
        params = {
            "q": query,
            "sortBy": "publishedAt",
            "pageSize": min(limit, 20),
            "language": "en",
            "apiKey": settings.news_api_key,
        }
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("NewsAPI fetch failed for '%s': %s", query, exc)
            return []

        retrieved_at = datetime.now(UTC)
        items: list[NewsArticleItem] = []
        for raw in data.get("articles", []):
            title = (raw.get("title") or "").strip()
            article_url = (raw.get("url") or "").strip()
            if not title or not article_url:
                continue
            source_name = (raw.get("source") or {}).get("name") or "NewsAPI"
            items.append(
                NewsArticleItem(
                    title=title,
                    url=article_url,
                    source_name=str(source_name),
                    published_at=_parse_datetime(raw.get("publishedAt")),
                    summary=raw.get("description"),
                    provider="NewsAPI",
                    retrieved_at=retrieved_at,
                )
            )
        return items

    async def _fetch_yfinance_news(self, ticker: str) -> list[NewsArticleItem]:
        def _fetch() -> list[dict]:
            tk = yf.Ticker(ticker)
            return list(tk.news or [])

        try:
            raw_items = await asyncio.to_thread(_fetch)
        except Exception as exc:  # noqa: BLE001
            logger.warning("yfinance news fetch failed for '%s': %s", ticker, exc)
            return []

        retrieved_at = datetime.now(UTC)
        items: list[NewsArticleItem] = []
        for raw in raw_items:
            content = raw.get("content") if isinstance(raw.get("content"), dict) else raw
            title = (content.get("title") or "").strip()
            canonical = content.get("canonicalUrl") or content.get("clickThroughUrl") or {}
            url = (
                canonical.get("url")
                if isinstance(canonical, dict)
                else content.get("link") or raw.get("link") or ""
            )
            url = str(url).strip()
            if not title or not url:
                continue
            provider_obj = content.get("provider")
            source_name = (
                provider_obj.get("displayName")
                if isinstance(provider_obj, dict)
                else content.get("publisher") or "Yahoo Finance"
            )
            pub_date = _parse_datetime(
                content.get("pubDate") or raw.get("providerPublishTime")
            )
            items.append(
                NewsArticleItem(
                    title=title,
                    url=url,
                    source_name=str(source_name),
                    published_at=pub_date,
                    summary=content.get("summary"),
                    provider="Yahoo Finance",
                    retrieved_at=retrieved_at,
                )
            )
        return items

    async def _fetch_google_news_rss(self, query: str) -> list[NewsArticleItem]:
        rss_url = (
            f"https://news.google.com/rss/search?q={quote_plus(query)}"
            "&hl=en-US&gl=US&ceid=US:en"
        )
        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                resp = await client.get(rss_url)
                resp.raise_for_status()
                xml_text = resp.text
        except Exception as exc:  # noqa: BLE001
            logger.warning("Google News RSS fetch failed for '%s': %s", query, exc)
            return []

        retrieved_at = datetime.now(UTC)
        items: list[NewsArticleItem] = []
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as exc:
            logger.warning("Google News RSS XML parse failed: %s", exc)
            return []

        for item_el in root.findall("./channel/item"):
            title = (item_el.findtext("title") or "").strip()
            link = (item_el.findtext("link") or "").strip()
            pub_date_raw = item_el.findtext("pubDate")
            source_el = item_el.find("source")
            source_name = (
                source_el.text.strip()
                if source_el is not None and source_el.text
                else "Google News RSS"
            )
            if not title or not link:
                continue
            items.append(
                NewsArticleItem(
                    title=title,
                    url=link,
                    source_name=source_name,
                    published_at=_parse_datetime(pub_date_raw),
                    summary=None,
                    provider="Google News RSS",
                    retrieved_at=retrieved_at,
                )
            )
        return items

    async def get_news(
        self, ticker: str, company_name: str | None = None, limit: int = 15
    ) -> list[NewsArticleItem]:
        query = f'"{company_name}" OR {ticker}' if company_name else ticker
        newsapi_items, yf_items, rss_items = await asyncio.gather(
            self._fetch_newsapi(company_name or ticker, limit),
            self._fetch_yfinance_news(ticker),
            self._fetch_google_news_rss(query),
        )
        combined = newsapi_items + yf_items + rss_items
        return _deduplicate_articles(combined, limit=limit)
