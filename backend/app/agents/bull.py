from pydantic import BaseModel

from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.agents import (
    CompetitorAnalysisResult,
    FinancialAnalysisResult,
    NewsAnalysisResult,
    TechnicalAnalysisResult,
)
from app.schemas.debate import DebateArgument
from app.schemas.evidence import EvidenceItem


class _BullOutput(BaseModel):
    arguments: list[DebateArgument]


class BullAgent:
    """Constructs the strongest evidence-backed positive case with explicit assumptions."""

    AGENT_NAME = "BullAgent"

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or get_llm_client()

    async def build_case(
        self,
        company_name: str,
        ticker: str,
        financial_result: FinancialAnalysisResult | None,
        news_result: NewsAnalysisResult | None,
        technical_result: TechnicalAnalysisResult | None,
        competitor_result: CompetitorAnalysisResult | None,
        evidence: list[EvidenceItem],
    ) -> list[DebateArgument]:
        valid_ids = {ev.id for ev in evidence}

        if self.llm_client.is_configured and evidence:
            ev_text = "\n".join(
                f"- [{ev.id}] ({ev.agent_name}, rel={ev.reliability}): {ev.claim}"
                for ev in evidence[:24]
            )
            llm_out = await self.llm_client.generate_structured(
                system_prompt=(
                    "You are BullAgent for The Research Desk. Build the strongest evidence-backed "
                    "positive thesis. Cite ONLY provided evidence_ids, never invent numbers, and "
                    "explicitly state assumptions for every argument."
                ),
                user_prompt=(
                    f"Company: {company_name} ({ticker})\nEvidence:\n{ev_text}\n"
                    "Return up to 4 ranked Bull arguments (side='bull')."
                ),
                response_model=_BullOutput,
            )
            if llm_out is not None and llm_out.arguments:
                cleaned: list[DebateArgument] = []
                for idx, arg in enumerate(llm_out.arguments[:4], start=1):
                    cited = [eid for eid in arg.evidence_ids if eid in valid_ids]
                    cleaned.append(
                        arg.model_copy(
                            update={
                                "id": f"BULL-{idx:03d}",
                                "side": "bull",
                                "rank": idx,
                                "evidence_ids": cited,
                            }
                        )
                    )
                return cleaned

        return self._deterministic_bull_case(
            company_name,
            ticker,
            financial_result,
            news_result,
            technical_result,
            competitor_result,
            evidence,
        )

    @staticmethod
    def _deterministic_bull_case(
        company_name: str,
        ticker: str,
        financial_result: FinancialAnalysisResult | None,
        news_result: NewsAnalysisResult | None,
        technical_result: TechnicalAnalysisResult | None,
        competitor_result: CompetitorAnalysisResult | None,
        evidence: list[EvidenceItem],
    ) -> list[DebateArgument]:
        args: list[DebateArgument] = []
        fin_evs = [ev.id for ev in evidence if ev.agent_name == "FinancialAgent"]
        news_evs = [ev.id for ev in evidence if ev.agent_name == "NewsAgent"]
        tech_evs = [ev.id for ev in evidence if ev.agent_name == "TechnicalAgent"]
        peer_evs = [ev.id for ev in evidence if ev.agent_name == "CompetitorAgent"]

        if financial_result and financial_result.metrics:
            m = financial_result.metrics
            if (m.operating_margin is not None and m.operating_margin > 0) or (
                m.free_cash_flow is not None and m.free_cash_flow > 0
            ):
                parts = []
                if m.operating_margin is not None and m.operating_margin > 0:
                    parts.append(f"operating margin of {m.operating_margin * 100:.2f}%")
                if m.free_cash_flow is not None and m.free_cash_flow > 0:
                    parts.append(f"positive free cash flow ({m.free_cash_flow:,.0f})")
                args.append(
                    DebateArgument(
                        id=f"BULL-{len(args) + 1:03d}",
                        side="bull",
                        rank=len(args) + 1,
                        title="Profitability and cash generation support resilience",
                        claim=(
                            f"{company_name} ({ticker}) demonstrates {' and '.join(parts)}."
                        ),
                        evidence_ids=fin_evs[:3],
                        assumptions=[
                            "Current margin structure is sustainable without major cost inflation.",
                            "Working capital requirements remain stable.",
                        ],
                        strength=0.78,
                    )
                )

            if m.revenue_growth is not None and m.revenue_growth > 0:
                args.append(
                    DebateArgument(
                        id=f"BULL-{len(args) + 1:03d}",
                        side="bull",
                        rank=len(args) + 1,
                        title="Top-line revenue expansion",
                        claim=(
                            f"Reported trailing revenue growth is {m.revenue_growth * 100:+.2f}%."
                        ),
                        evidence_ids=fin_evs[:2],
                        assumptions=[
                            "Demand drivers persist over the medium-to-long term.",
                        ],
                        strength=0.72,
                    )
                )

        if news_result and news_result.overall_sentiment in ("positive", "mixed") and news_evs:
            args.append(
                DebateArgument(
                    id=f"BULL-{len(args) + 1:03d}",
                    side="bull",
                    rank=len(args) + 1,
                    title="Constructive recent news and operational catalysts",
                    claim=news_result.summary,
                    evidence_ids=news_evs[:3],
                    assumptions=["Reported positive headlines translate into realized earnings."],
                    strength=0.64,
                )
            )

        if technical_result and technical_result.indicators.trend_regime == "bullish" and tech_evs:
            args.append(
                DebateArgument(
                    id=f"BULL-{len(args) + 1:03d}",
                    side="bull",
                    rank=len(args) + 1,
                    title="Positive price momentum above moving averages",
                    claim=technical_result.summary,
                    evidence_ids=tech_evs[:2],
                    assumptions=["Trend continuation without sudden macro risk-off shock."],
                    strength=0.6,
                )
            )

        if competitor_result and competitor_result.peers and peer_evs:
            args.append(
                DebateArgument(
                    id=f"BULL-{len(args) + 1:03d}",
                    side="bull",
                    rank=len(args) + 1,
                    title="Peer-benchmarked market positioning",
                    claim=competitor_result.summary,
                    evidence_ids=peer_evs[:2],
                    assumptions=["Relative peer valuation multiples remain comparable."],
                    strength=0.58,
                )
            )

        if not args:
            args.append(
                DebateArgument(
                    id="BULL-001",
                    side="bull",
                    rank=1,
                    title="Limited positive quantitative evidence retrieved",
                    claim=(
                        f"Available data for {company_name} ({ticker}) provides limited strong "
                        "bullish catalysts; any upside case relies on unverified future execution."
                    ),
                    evidence_ids=[ev.id for ev in evidence[:2]],
                    assumptions=["Future filings or earnings clarify growth trajectory."],
                    strength=0.35,
                )
            )

        return args[:4]
