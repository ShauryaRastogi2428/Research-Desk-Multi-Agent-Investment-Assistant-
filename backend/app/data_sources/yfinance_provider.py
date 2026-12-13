import asyncio
import math
from datetime import UTC, datetime
from typing import Any

import httpx
import pandas as pd
import yfinance as yf

from app.data_sources.base import CompanyLookupProvider, MarketDataProvider
from app.schemas.data_layer import (
    CompanyProfile,
    CompanySearchResult,
    FinancialStatementSnapshot,
    MarketDataBundle,
    PriceBar,
)

_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        num = float(value)
        if math.isnan(num) or math.isinf(num):
            return None
        return num
    except (TypeError, ValueError):
        return None


def _safe_int(value: Any) -> int | None:
    num = _safe_float(value)
    return int(num) if num is not None else None


def _df_lookup(df: pd.DataFrame | None, col: Any, row_candidates: list[str]) -> float | None:
    if df is None or df.empty or col not in df.columns:
        return None
    for row_name in row_candidates:
        if row_name in df.index:
            val = _safe_float(df.loc[row_name, col])
            if val is not None:
                return val
    return None


class YahooFinanceProvider(CompanyLookupProvider, MarketDataProvider):
    """Real market, profile, and financial statement provider backed by yfinance."""

    SOURCE_NAME = "Yahoo Finance (yfinance)"

    @staticmethod
    def _quote_url(ticker: str) -> str:
        return f"https://finance.yahoo.com/quote/{ticker}"

    async def _fetch_chart_fallback(
        self, ticker: str, range_str: str = "6mo"
    ) -> tuple[dict[str, Any], list[PriceBar]]:
        """Direct Yahoo v8 chart fallback when yfinance crumb/info is blocked on cloud IPs."""
        for host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
            url = f"https://{host}/v8/finance/chart/{ticker}"
            try:
                async with httpx.AsyncClient(timeout=8.0, headers=_BROWSER_HEADERS) as client:
                    resp = await client.get(url, params={"range": range_str, "interval": "1d"})
                    if resp.status_code != 200:
                        continue
                    payload = resp.json()
                result_list = (payload.get("chart") or {}).get("result") or []
                if not result_list:
                    continue
                res = result_list[0]
                meta = dict(res.get("meta") or {})
                timestamps = res.get("timestamp") or []
                quote = ((res.get("indicators") or {}).get("quote") or [{}])[0]
                opens = quote.get("open") or []
                highs = quote.get("high") or []
                lows = quote.get("low") or []
                closes = quote.get("close") or []
                volumes = quote.get("volume") or []

                bars: list[PriceBar] = []
                for idx, ts in enumerate(timestamps):
                    o = _safe_float(opens[idx] if idx < len(opens) else None)
                    h = _safe_float(highs[idx] if idx < len(highs) else None)
                    l_val = _safe_float(lows[idx] if idx < len(lows) else None)
                    c = _safe_float(closes[idx] if idx < len(closes) else None)
                    if None in (o, h, l_val, c):
                        continue
                    bars.append(
                        PriceBar(
                            date=datetime.fromtimestamp(int(ts), tz=UTC),
                            open=o,  # type: ignore[arg-type]
                            high=h,  # type: ignore[arg-type]
                            low=l_val,  # type: ignore[arg-type]
                            close=c,  # type: ignore[arg-type]
                            volume=_safe_float(volumes[idx] if idx < len(volumes) else None),
                        )
                    )
                return meta, bars
            except Exception:  # noqa: BLE001
                continue
        return {}, []

    async def search_companies(self, query: str, limit: int = 8) -> list[CompanySearchResult]:
        cleaned = query.strip()
        if not cleaned:
            return []

        def _run_search() -> list[dict[str, Any]]:
            try:
                search = yf.Search(cleaned, max_results=limit)
                return list(getattr(search, "quotes", []) or [])
            except Exception:  # noqa: BLE001
                return []

        quotes = await asyncio.to_thread(_run_search)
        if not quotes:
            try:
                async with httpx.AsyncClient(timeout=8.0, headers=_BROWSER_HEADERS) as client:
                    resp = await client.get(
                        "https://query2.finance.yahoo.com/v1/finance/search",
                        params={"q": cleaned, "quotesCount": limit, "newsCount": 0},
                    )
                    if resp.status_code == 200:
                        quotes = list(resp.json().get("quotes") or [])
            except Exception:  # noqa: BLE001
                quotes = []

        results: list[CompanySearchResult] = []
        for item in quotes:
            symbol = item.get("symbol")
            name = item.get("shortname") or item.get("longname") or symbol
            if not symbol or not name:
                continue
            results.append(
                CompanySearchResult(
                    ticker=str(symbol),
                    name=str(name),
                    exchange=item.get("exchDisp") or item.get("exchange"),
                    quote_type=item.get("quoteType"),
                    sector=item.get("sectorDisp") or item.get("sector"),
                    industry=item.get("industryDisp") or item.get("industry"),
                    source_name=self.SOURCE_NAME,
                )
            )
        results.sort(key=lambda r: 0 if r.quote_type == "EQUITY" else 1)
        return results[:limit]

    async def get_company_profile(self, ticker: str) -> CompanyProfile | None:
        normalized_ticker = ticker.strip().upper()
        if not normalized_ticker:
            return None

        def _fetch_info() -> dict[str, Any]:
            try:
                tk = yf.Ticker(normalized_ticker)
                return dict(tk.info or {})
            except Exception:  # noqa: BLE001
                return {}

        info = await asyncio.to_thread(_fetch_info)
        name = info.get("longName") or info.get("shortName")
        has_market_signal = any(
            info.get(k) is not None
            for k in ("currentPrice", "regularMarketPrice", "previousClose", "marketCap")
        )
        if not name and not has_market_signal:
            meta, bars = await self._fetch_chart_fallback(normalized_ticker, range_str="5d")
            if not meta and not bars:
                return None
            return CompanyProfile(
                ticker=str(meta.get("symbol") or normalized_ticker),
                name=str(meta.get("longName") or meta.get("shortName") or normalized_ticker),
                exchange=meta.get("fullExchangeName") or meta.get("exchangeName"),
                currency=meta.get("currency"),
                source_name=self.SOURCE_NAME,
                source_url=self._quote_url(normalized_ticker),
                retrieved_at=datetime.now(UTC),
            )

        return CompanyProfile(
            ticker=info.get("symbol") or normalized_ticker,
            name=str(name or normalized_ticker),
            exchange=info.get("exchange") or info.get("fullExchangeName"),
            sector=info.get("sector"),
            industry=info.get("industry"),
            currency=info.get("currency"),
            country=info.get("country"),
            website=info.get("website"),
            description=info.get("longBusinessSummary"),
            market_cap=_safe_float(info.get("marketCap")),
            employees=_safe_int(info.get("fullTimeEmployees")),
            source_name=self.SOURCE_NAME,
            source_url=self._quote_url(normalized_ticker),
            retrieved_at=datetime.now(UTC),
        )

    async def get_market_data(self, ticker: str, period: str = "6mo") -> MarketDataBundle:
        normalized_ticker = ticker.strip().upper()

        def _fetch_all() -> tuple[
            dict[str, Any], pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame
        ]:
            tk = yf.Ticker(normalized_ticker)
            try:
                info = dict(tk.info or {})
            except Exception:  # noqa: BLE001
                info = {}
            try:
                hist = tk.history(period=period, interval="1d")
            except Exception:  # noqa: BLE001
                hist = pd.DataFrame()
            try:
                income_stmt = tk.income_stmt
                balance_sheet = tk.balance_sheet
                cashflow = tk.cashflow
            except Exception:  # noqa: BLE001
                income_stmt = pd.DataFrame()
                balance_sheet = pd.DataFrame()
                cashflow = pd.DataFrame()
            return info, hist, income_stmt, balance_sheet, cashflow

        info, hist, income_stmt, balance_sheet, cashflow = await asyncio.to_thread(_fetch_all)
        retrieved_at = datetime.now(UTC)

        chart_meta: dict[str, Any] = {}
        chart_bars: list[PriceBar] = []
        if hist is None or hist.empty or not info:
            chart_meta, chart_bars = await self._fetch_chart_fallback(
                normalized_ticker, range_str=period
            )

        current_price = _safe_float(
            info.get("currentPrice")
            or info.get("regularMarketPrice")
            or chart_meta.get("regularMarketPrice")
            or (chart_bars[-1].close if chart_bars else None)
        )
        previous_close = _safe_float(
            info.get("previousClose")
            or info.get("regularMarketPreviousClose")
            or chart_meta.get("chartPreviousClose")
            or (chart_bars[-2].close if len(chart_bars) >= 2 else None)
        )
        day_change_percent: float | None = None
        if current_price is not None and previous_close not in (None, 0):
            day_change_percent = round(
                ((current_price - previous_close) / previous_close) * 100.0, 4
            )

        currency = info.get("currency") or chart_meta.get("currency")
        ttm_snapshot = FinancialStatementSnapshot(
            period="TTM / Latest Quote",
            revenue=_safe_float(info.get("totalRevenue")),
            net_income=_safe_float(info.get("netIncomeToCommon")),
            gross_profit=_safe_float(info.get("grossProfits")),
            operating_margin=_safe_float(info.get("operatingMargins")),
            profit_margin=_safe_float(info.get("profitMargins")),
            total_debt=_safe_float(info.get("totalDebt")),
            total_cash=_safe_float(info.get("totalCash")),
            debt_to_equity=_safe_float(info.get("debtToEquity")),
            free_cash_flow=_safe_float(info.get("freeCashflow")),
            eps_trailing=_safe_float(info.get("trailingEps")),
            eps_forward=_safe_float(info.get("forwardEps")),
            pe_trailing=_safe_float(info.get("trailingPE")),
            pe_forward=_safe_float(info.get("forwardPE")),
            revenue_growth=_safe_float(info.get("revenueGrowth")),
            currency=currency,
        )

        annual_financials: list[FinancialStatementSnapshot] = []
        if income_stmt is not None and not income_stmt.empty:
            for col in list(income_stmt.columns)[:4]:
                period_label = (
                    col.strftime("%Y-%m-%d") if hasattr(col, "strftime") else str(col)
                )
                rev = _df_lookup(income_stmt, col, ["Total Revenue", "Operating Revenue"])
                op_inc = _df_lookup(income_stmt, col, ["Operating Income", "EBIT"])
                net_inc = _df_lookup(
                    income_stmt, col, ["Net Income", "Net Income Common Stockholders"]
                )
                gross = _df_lookup(income_stmt, col, ["Gross Profit"])
                debt = _df_lookup(balance_sheet, col, ["Total Debt", "Long Term Debt"])
                cash = _df_lookup(
                    balance_sheet,
                    col,
                    [
                        "Cash And Cash Equivalents",
                        "Cash Cash Equivalents And Short Term Investments",
                    ],
                )
                fcf = _df_lookup(cashflow, col, ["Free Cash Flow"])
                op_margin = (
                    (op_inc / rev) if (op_inc is not None and rev not in (None, 0)) else None
                )
                prof_margin = (
                    (net_inc / rev) if (net_inc is not None and rev not in (None, 0)) else None
                )
                annual_financials.append(
                    FinancialStatementSnapshot(
                        period=period_label,
                        revenue=rev,
                        net_income=net_inc,
                        gross_profit=gross,
                        operating_income=op_inc,
                        operating_margin=op_margin,
                        profit_margin=prof_margin,
                        total_debt=debt,
                        total_cash=cash,
                        free_cash_flow=fcf,
                        currency=currency,
                    )
                )

        price_history: list[PriceBar] = []
        if hist is not None and not hist.empty:
            for idx, row in hist.iterrows():
                dt = idx.to_pydatetime() if hasattr(idx, "to_pydatetime") else datetime.now(UTC)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=UTC)
                open_p = _safe_float(row.get("Open"))
                high_p = _safe_float(row.get("High"))
                low_p = _safe_float(row.get("Low"))
                close_p = _safe_float(row.get("Close"))
                if None in (open_p, high_p, low_p, close_p):
                    continue
                price_history.append(
                    PriceBar(
                        date=dt,
                        open=open_p,  # type: ignore[arg-type]
                        high=high_p,  # type: ignore[arg-type]
                        low=low_p,  # type: ignore[arg-type]
                        close=close_p,  # type: ignore[arg-type]
                        volume=_safe_float(row.get("Volume")),
                    )
                )
        if not price_history and chart_bars:
            price_history = chart_bars

        missing_fields: list[str] = []
        for field_name, val in (
            ("current_price", current_price),
            ("market_cap", _safe_float(info.get("marketCap"))),
            ("revenue", ttm_snapshot.revenue),
            ("net_income", ttm_snapshot.net_income),
            ("operating_margin", ttm_snapshot.operating_margin),
            ("debt_to_equity", ttm_snapshot.debt_to_equity),
            ("free_cash_flow", ttm_snapshot.free_cash_flow),
            ("price_history", price_history or None),
        ):
            if val is None:
                missing_fields.append(field_name)

        return MarketDataBundle(
            ticker=normalized_ticker,
            current_price=current_price,
            previous_close=previous_close,
            day_change_percent=day_change_percent,
            fifty_two_week_high=_safe_float(info.get("fiftyTwoWeekHigh")),
            fifty_two_week_low=_safe_float(info.get("fiftyTwoWeekLow")),
            market_cap=_safe_float(info.get("marketCap")),
            currency=currency,
            financials=ttm_snapshot,
            annual_financials=annual_financials,
            price_history=price_history,
            missing_fields=missing_fields,
            source_name=self.SOURCE_NAME,
            source_url=self._quote_url(normalized_ticker),
            retrieved_at=retrieved_at,
        )
