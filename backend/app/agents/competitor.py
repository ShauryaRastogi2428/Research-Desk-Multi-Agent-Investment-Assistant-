import asyncio
import statistics

from pydantic import BaseModel

from app.data_sources.base import CompanyLookupProvider, MarketDataProvider
from app.data_sources.yfinance_provider import YahooFinanceProvider
from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.agents import (
    AgentFinding,
    CompetitorAnalysisResult,
    CompetitorComparisonItem,
)
from app.schemas.data_layer import CompanyProfile, MarketDataBundle

_KNOWN_PEERS: dict[str, list[str]] = {
    "RELIANCE.NS": ["ONGC.NS", "IOC.NS", "BPCL.NS", "BHARTIARTL.NS"],
    "TCS.NS": ["INFY.NS", "WIPRO.NS", "HCLTECH.NS"],
    "INFY.NS": ["TCS.NS", "WIPRO.NS", "HCLTECH.NS"],
    "HDFCBANK.NS": ["ICICIBANK.NS", "SBIN.NS", "KOTAKBANK.NS"],
    "AAPL": ["MSFT", "GOOGL", "AMZN"],
    "MSFT": ["AAPL", "GOOGL", "AMZN"],
    "GOOGL": ["MSFT", "META", "AMZN"],
    "NVDA": ["AMD", "INTC", "AVGO"],
    "TSLA": ["GM", "F", "RIVN"],
}


class _CompetitorSynthesis(BaseModel):
    summary: str
    uncertainty_notes: list[str]


class CompetitorAgent:
    """Identifies real peers and compares valuation, margins, scale, and growth."""

    AGENT_NAME = "CompetitorAgent"

    def __init__(
        self,
        lookup_provider: CompanyLookupProvider | None = None,
        market_provider: MarketDataProvider | None = None,
        llm_client: LLMClient | None = None,
    ) -> None:
        yf_provider = YahooFinanceProvider()
        self.lookup_provider = lookup_provider or yf_provider
        self.market_provider = market_provider or yf_provider
        self.llm_client = llm_client or get_llm_client()

    async def _discover_peer_tickers(
        self, profile: CompanyProfile, max_peers: int = 3
    ) -> list[str]:
        ticker_upper = profile.ticker.upper()
        if ticker_upper in _KNOWN_PEERS:
            return _KNOWN_PEERS[ticker_upper][:max_peers]

        query = profile.industry or profile.sector or ""
        if not query:
            return []

        results = await self.lookup_provider.search_companies(query, limit=max_peers + 3)
        peers: list[str] = []
        for res in results:
            cand = res.ticker.upper()
            if cand != ticker_upper and cand not in peers:
                peers.append(cand)
            if len(peers) >= max_peers:
                break
        return peers

    async def _fetch_peer(self, peer_ticker: str) -> CompetitorComparisonItem | None:
        try:
            peer_profile, peer_market = await asyncio.gather(
                self.lookup_provider.get_company_profile(peer_ticker),
                self.market_provider.get_market_data(peer_ticker, period="1mo"),
            )
            if peer_profile is None:
                return None
            fin = peer_market.financials
            return CompetitorComparisonItem(
                ticker=peer_profile.ticker,
                name=peer_profile.name,
                market_cap=peer_market.market_cap or peer_profile.market_cap,
                revenue_growth=fin.revenue_growth if fin else None,
                profit_margin=fin.profit_margin if fin else None,
                operating_margin=fin.operating_margin if fin else None,
                pe_trailing=fin.pe_trailing if fin else None,
                source_name=peer_market.source_name,
                source_url=peer_market.source_url,
            )
        except Exception:  # noqa: BLE001
            return None

    async def analyze(
        self, profile: CompanyProfile, market_data: MarketDataBundle
    ) -> CompetitorAnalysisResult:
        peer_tickers = await self._discover_peer_tickers(profile, max_peers=3)
        fetched = await asyncio.gather(*(self._fetch_peer(tk) for tk in peer_tickers))
        peers = [p for p in fetched if p is not None]

        missing_data: list[str] = []
        uncertainty_notes: list[str] = []
        findings: list[AgentFinding] = []

        if not peers:
            missing_data.append("peer_comparison_data")
            uncertainty_notes.append(
                f"No peer comparison data could be retrieved for {profile.ticker}."
            )
            return CompetitorAnalysisResult(
                ticker=profile.ticker,
                sector=profile.sector,
                industry=profile.industry,
                peers=[],
                summary=f"Peer comparison unavailable for {profile.name} ({profile.ticker}).",
                findings=[],
                missing_data=missing_data,
                uncertainty_notes=uncertainty_notes,
                llm_used=False,
            )

        if len(peers) < 2:
            uncertainty_notes.append("Only 1 peer retrieved; relative comparison sample is small.")

        for idx, peer in enumerate(peers, start=1):
            parts: list[str] = []
            if peer.pe_trailing is not None:
                parts.append(f"P/E={peer.pe_trailing:.2f}x")
            if peer.operating_margin is not None:
                parts.append(f"op_margin={peer.operating_margin * 100:.2f}%")
            if peer.revenue_growth is not None:
                parts.append(f"rev_growth={peer.revenue_growth * 100:.2f}%")
            metrics_desc = ", ".join(parts) if parts else "limited metrics available"
            findings.append(
                AgentFinding(
                    id=f"comp-fact-{idx}",
                    agent_name=self.AGENT_NAME,
                    claim_type="FACT",
                    statement=f"Peer {peer.name} ({peer.ticker}): {metrics_desc}.",
                    source_name=peer.source_name,
                    source_url=peer.source_url,
                    confidence=0.85,
                )
            )

        target_pe = market_data.financials.pe_trailing if market_data.financials else None
        peer_pes = [p.pe_trailing for p in peers if p.pe_trailing is not None]
        if target_pe is not None and peer_pes:
            median_pe = round(statistics.median(peer_pes), 2)
            rel = "premium" if target_pe > median_pe else "discount"
            findings.append(
                AgentFinding(
                    id="comp-calc-pe",
                    agent_name=self.AGENT_NAME,
                    claim_type="CALCULATION",
                    statement=(
                        f"{profile.ticker} trailing P/E ({target_pe:.2f}x) trades at a {rel} "
                        f"to retrieved peer median P/E ({median_pe:.2f}x)."
                    ),
                    metric_name="peer_median_pe",
                    metric_value=median_pe,
                    unit="x",
                    source_name=market_data.source_name,
                    source_url=market_data.source_url,
                    confidence=0.82,
                )
            )

        llm_used = False
        summary = ""
        if self.llm_client.is_configured:
            peer_lines = "\n".join(f"- {f.statement}" for f in findings)
            synthesis = await self.llm_client.generate_structured(
                system_prompt=(
                    "You are CompetitorAgent for The Research Desk. Compare ONLY using the "
                    "provided peer metrics. Never invent competitor numbers."
                ),
                user_prompt=(
                    f"Target: {profile.name} ({profile.ticker}), Sector: {profile.sector}\n"
                    f"Peer Data:\n{peer_lines}"
                ),
                response_model=_CompetitorSynthesis,
            )
            if synthesis is not None:
                llm_used = True
                summary = synthesis.summary
                uncertainty_notes.extend(synthesis.uncertainty_notes)

        if not summary:
            peer_names = ", ".join(f"{p.name} ({p.ticker})" for p in peers)
            summary = (
                f"Compared {profile.name} ({profile.ticker}) against "
                f"{len(peers)} peers: {peer_names}."
            )

        findings.append(
            AgentFinding(
                id="comp-interp-1",
                agent_name=self.AGENT_NAME,
                claim_type="INTERPRETATION",
                statement=summary,
                source_name="Aggregated Peer Market Data",
                confidence=0.72,
            )
        )

        return CompetitorAnalysisResult(
            ticker=profile.ticker,
            sector=profile.sector,
            industry=profile.industry,
            peers=peers,
            summary=summary,
            findings=findings,
            missing_data=missing_data,
            uncertainty_notes=list(dict.fromkeys(uncertainty_notes)),
            llm_used=llm_used,
        )
