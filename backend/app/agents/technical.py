import math

import numpy as np
import pandas as pd
from pydantic import BaseModel

from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.agents import AgentFinding, TechnicalAnalysisResult, TechnicalIndicators
from app.schemas.data_layer import MarketDataBundle


class _TechnicalSynthesis(BaseModel):
    summary: str
    uncertainty_notes: list[str]


class TechnicalAgent:
    """Computes quantitative technical indicators from OHLCV price history."""

    AGENT_NAME = "TechnicalAgent"

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or get_llm_client()

    async def analyze(self, market_data: MarketDataBundle) -> TechnicalAnalysisResult:
        bars = sorted(market_data.price_history, key=lambda b: b.date)
        missing_data: list[str] = []
        uncertainty_notes: list[str] = []
        findings: list[AgentFinding] = []
        source_name = market_data.source_name
        source_url = market_data.source_url

        if len(bars) < 20:
            missing_data.append("sufficient_price_history (need >= 20 daily bars)")
            return TechnicalAnalysisResult(
                ticker=market_data.ticker,
                summary=(
                    f"Insufficient price history for {market_data.ticker} "
                    f"({len(bars)} bars retrieved; at least 20 required)."
                ),
                indicators=TechnicalIndicators(
                    as_of_date=bars[-1].date if bars else None,
                    latest_close=bars[-1].close if bars else None,
                    trend_regime="insufficient_data",
                ),
                findings=[],
                missing_data=missing_data,
                uncertainty_notes=[
                    "Technical indicators cannot be reliably computed with <20 bars."
                ],
                llm_used=False,
            )

        closes = pd.Series([b.close for b in bars], dtype=float)
        volumes = pd.Series(
            [b.volume if b.volume is not None else np.nan for b in bars], dtype=float
        )
        as_of_date = bars[-1].date
        latest_close = round(float(closes.iloc[-1]), 4)

        sma_20 = round(float(closes.rolling(20).mean().iloc[-1]), 4)
        sma_50 = round(float(closes.rolling(50).mean().iloc[-1]), 4) if len(closes) >= 50 else None
        sma_200 = (
            round(float(closes.rolling(200).mean().iloc[-1]), 4) if len(closes) >= 200 else None
        )
        if sma_50 is None:
            missing_data.append("sma_50 (need >= 50 bars)")
        if sma_200 is None:
            missing_data.append("sma_200 (need >= 200 bars)")

        rsi_14: float | None = None
        if len(closes) >= 15:
            delta = closes.diff()
            gain = delta.clip(lower=0.0).ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
            loss = (-delta.clip(upper=0.0)).ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
            last_gain = float(gain.iloc[-1])
            last_loss = float(loss.iloc[-1])
            if last_loss == 0.0:
                rsi_14 = 100.0 if last_gain > 0 else 50.0
            else:
                rs = last_gain / last_loss
                rsi_14 = round(100.0 - (100.0 / (1.0 + rs)), 2)

        macd_val: float | None = None
        macd_sig: float | None = None
        if len(closes) >= 35:
            ema_12 = closes.ewm(span=12, adjust=False).mean()
            ema_26 = closes.ewm(span=26, adjust=False).mean()
            macd_series = ema_12 - ema_26
            signal_series = macd_series.ewm(span=9, adjust=False).mean()
            macd_val = round(float(macd_series.iloc[-1]), 4)
            macd_sig = round(float(signal_series.iloc[-1]), 4)
        else:
            missing_data.append("macd (need >= 35 bars)")

        vol_30d: float | None = None
        returns = closes.pct_change().dropna()
        if len(returns) >= 30:
            std_30 = float(returns.iloc[-30:].std(ddof=1))
            if not math.isnan(std_30):
                vol_30d = round(std_30 * math.sqrt(252) * 100.0, 2)
        else:
            missing_data.append("volatility_30d_annualized (need >= 31 bars)")

        running_max = closes.cummax()
        drawdowns = ((closes - running_max) / running_max) * 100.0
        max_drawdown_pct = round(float(drawdowns.min()), 2)

        valid_volumes = volumes.dropna()
        avg_vol_20d = (
            round(float(valid_volumes.iloc[-20:].mean()), 2) if len(valid_volumes) >= 20 else None
        )
        latest_vol = (
            round(float(valid_volumes.iloc[-1]), 2) if not valid_volumes.empty else None
        )
        volume_ratio = (
            round(latest_vol / avg_vol_20d, 2)
            if (latest_vol is not None and avg_vol_20d not in (None, 0.0))
            else None
        )

        trend_regime = self._classify_trend(latest_close, sma_20, sma_50, rsi_14)

        indicators = TechnicalIndicators(
            as_of_date=as_of_date,
            latest_close=latest_close,
            sma_20=sma_20,
            sma_50=sma_50,
            sma_200=sma_200,
            rsi_14=rsi_14,
            macd=macd_val,
            macd_signal=macd_sig,
            volatility_30d_annualized=vol_30d,
            max_drawdown_pct=max_drawdown_pct,
            avg_volume_20d=avg_vol_20d,
            latest_volume=latest_vol,
            volume_ratio=volume_ratio,
            trend_regime=trend_regime,
        )

        findings.append(
            AgentFinding(
                id="tech-calc-sma",
                agent_name=self.AGENT_NAME,
                claim_type="CALCULATION",
                statement=(
                    f"Latest close ({latest_close}) vs SMA-20 ({sma_20})"
                    + (f" and SMA-50 ({sma_50})" if sma_50 is not None else "")
                    + f" indicates a {trend_regime} short-term trend."
                ),
                metric_name="sma_20",
                metric_value=sma_20,
                unit=market_data.currency,
                source_name=source_name,
                source_url=source_url,
                source_date=as_of_date,
                confidence=0.9,
            )
        )
        if rsi_14 is not None:
            findings.append(
                AgentFinding(
                    id="tech-calc-rsi",
                    agent_name=self.AGENT_NAME,
                    claim_type="CALCULATION",
                    statement=f"14-day RSI is {rsi_14:.2f}.",
                    metric_name="rsi_14",
                    metric_value=rsi_14,
                    unit="index",
                    source_name=source_name,
                    source_url=source_url,
                    source_date=as_of_date,
                    confidence=0.9,
                )
            )
        if vol_30d is not None:
            findings.append(
                AgentFinding(
                    id="tech-calc-vol",
                    agent_name=self.AGENT_NAME,
                    claim_type="CALCULATION",
                    statement=(
                        f"30-day annualized volatility is {vol_30d:.2f}% "
                        f"with max period drawdown of {max_drawdown_pct:.2f}%."
                    ),
                    metric_name="volatility_30d_annualized",
                    metric_value=vol_30d,
                    unit="%",
                    source_name=source_name,
                    source_url=source_url,
                    source_date=as_of_date,
                    confidence=0.9,
                )
            )

        if missing_data:
            uncertainty_notes.append(f"Unavailable indicators: {', '.join(missing_data)}.")

        llm_used = False
        summary = ""
        if self.llm_client.is_configured:
            calc_text = "\n".join(f"- {f.statement}" for f in findings)
            synthesis = await self.llm_client.generate_structured(
                system_prompt=(
                    "You are TechnicalAgent for The Research Desk. Summarize ONLY the provided "
                    "calculated indicators. Never predict future prices."
                ),
                user_prompt=(
                    f"Ticker: {market_data.ticker}\nCalculated indicators:\n{calc_text}\n"
                    f"Missing: {missing_data}"
                ),
                response_model=_TechnicalSynthesis,
            )
            if synthesis is not None:
                llm_used = True
                summary = synthesis.summary
                uncertainty_notes.extend(synthesis.uncertainty_notes)

        if not summary:
            summary = (
                f"{market_data.ticker} technical regime is {trend_regime} "
                f"(close={latest_close}, SMA-20={sma_20}"
                + (f", RSI-14={rsi_14:.2f}" if rsi_14 is not None else "")
                + (f", 30d vol={vol_30d:.2f}%" if vol_30d is not None else "")
                + ")."
            )

        findings.append(
            AgentFinding(
                id="tech-interp-1",
                agent_name=self.AGENT_NAME,
                claim_type="INTERPRETATION",
                statement=summary,
                source_name=source_name,
                source_url=source_url,
                source_date=as_of_date,
                confidence=0.78 if not missing_data else 0.65,
            )
        )

        return TechnicalAnalysisResult(
            ticker=market_data.ticker,
            summary=summary,
            indicators=indicators,
            findings=findings,
            missing_data=missing_data,
            uncertainty_notes=list(dict.fromkeys(uncertainty_notes)),
            llm_used=llm_used,
        )

    @staticmethod
    def _classify_trend(
        close: float,
        sma_20: float,
        sma_50: float | None,
        rsi_14: float | None,
    ) -> str:
        if sma_50 is not None:
            if close > sma_20 > sma_50 and (rsi_14 is None or rsi_14 >= 50):
                return "bullish"
            if close < sma_20 < sma_50 and (rsi_14 is None or rsi_14 <= 50):
                return "bearish"
            return "neutral"
        if close > sma_20:
            return "bullish"
        if close < sma_20:
            return "bearish"
        return "neutral"
