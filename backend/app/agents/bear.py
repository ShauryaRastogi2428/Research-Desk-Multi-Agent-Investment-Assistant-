from pydantic import BaseModel

from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.agents import (
    CompetitorAnalysisResult,
    FinancialAnalysisResult,
    NewsAnalysisResult,
    TechnicalAnalysisResult,
)
from app.schemas.contradiction import Contradiction
from app.schemas.debate import DebateArgument
from app.schemas.evidence import EvidenceItem


class _BearOutput(BaseModel):
    arguments: list[DebateArgument]


class BearAgent:
    """Constructs the strongest evidence-backed counter-case and downside risks."""

    AGENT_NAME = "BearAgent"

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
        contradictions: list[Contradiction],
        evidence: list[EvidenceItem],
    ) -> list[DebateArgument]:
        valid_ids = {ev.id for ev in evidence}

        if self.llm_client.is_configured and evidence:
            ev_text = "\n".join(
                f"- [{ev.id}] ({ev.agent_name}, rel={ev.reliability}): {ev.claim}"
                for ev in evidence[:24]
            )
            contra_text = "\n".join(
                f"- [{c.id}] ({c.severity}): {c.title} — {c.explanation}"
                for c in contradictions
            )
            llm_out = await self.llm_client.generate_structured(
                system_prompt=(
                    "You are BearAgent for The Research Desk. Attempt to disprove the bullish "
                    "thesis using ONLY provided evidence_ids and contradictions. Distinguish "
                    "temporary vs structural risks and explain downside mechanisms."
                ),
                user_prompt=(
                    f"Company: {company_name} ({ticker})\nEvidence:\n{ev_text}\n"
                    f"Contradictions:\n{contra_text or 'None'}\n"
                    "Return up to 4 ranked Bear arguments (side='bear')."
                ),
                response_model=_BearOutput,
            )
            if llm_out is not None and llm_out.arguments:
                cleaned: list[DebateArgument] = []
                for idx, arg in enumerate(llm_out.arguments[:4], start=1):
                    cited = [eid for eid in arg.evidence_ids if eid in valid_ids]
                    cleaned.append(
                        arg.model_copy(
                            update={
                                "id": f"BEAR-{idx:03d}",
                                "side": "bear",
                                "rank": idx,
                                "evidence_ids": cited,
                            }
                        )
                    )
                return cleaned

        return self._deterministic_bear_case(
            company_name,
            ticker,
            financial_result,
            news_result,
            technical_result,
            contradictions,
            evidence,
        )

    @staticmethod
    def _deterministic_bear_case(
        company_name: str,
        ticker: str,
        financial_result: FinancialAnalysisResult | None,
        news_result: NewsAnalysisResult | None,
        technical_result: TechnicalAnalysisResult | None,
        contradictions: list[Contradiction],
        evidence: list[EvidenceItem],
    ) -> list[DebateArgument]:
        args: list[DebateArgument] = []
        fin_evs = [ev.id for ev in evidence if ev.agent_name == "FinancialAgent"]
        news_evs = [ev.id for ev in evidence if ev.agent_name == "NewsAgent"]
        tech_evs = [ev.id for ev in evidence if ev.agent_name == "TechnicalAgent"]

        if contradictions:
            top = contradictions[0]
            args.append(
                DebateArgument(
                    id=f"BEAR-{len(args) + 1:03d}",
                    side="bear",
                    rank=len(args) + 1,
                    title=f"Unresolved evidence conflict: {top.title}",
                    claim=top.explanation,
                    evidence_ids=top.evidence_ids or fin_evs[:2],
                    assumptions=["Conflicting signals indicate execution or reporting risk."],
                    downside_mechanism=(
                        "If the weaker metric reflects underlying reality, valuation multiples "
                        "could compress once expectations reset."
                    ),
                    risk_nature="uncertain",
                    strength=0.76 if top.severity == "high" else 0.66,
                )
            )

        if financial_result and financial_result.metrics:
            m = financial_result.metrics
            if m.debt_to_equity is not None and m.debt_to_equity > 100:
                args.append(
                    DebateArgument(
                        id=f"BEAR-{len(args) + 1:03d}",
                        side="bear",
                        rank=len(args) + 1,
                        title="Balance-sheet leverage pressure",
                        claim=f"Debt-to-equity is elevated at {m.debt_to_equity:.2f}.",
                        evidence_ids=fin_evs[:2],
                        assumptions=["Financing costs remain elevated or cash flow softens."],
                        downside_mechanism=(
                            "Higher interest expense reduces net margins and capital flexibility."
                        ),
                        risk_nature="structural",
                        strength=0.72,
                    )
                )
            if (m.free_cash_flow is not None and m.free_cash_flow < 0) or (
                m.operating_margin is not None and m.operating_margin < 0
            ):
                args.append(
                    DebateArgument(
                        id=f"BEAR-{len(args) + 1:03d}",
                        side="bear",
                        rank=len(args) + 1,
                        title="Negative cash flow or operating margin strain",
                        claim=financial_result.health_assessment,
                        evidence_ids=fin_evs[:3],
                        assumptions=["Capital intensity or margin pressure persists."],
                        downside_mechanism="Sustained cash burn may require external financing.",
                        risk_nature="structural",
                        strength=0.75,
                    )
                )

        if technical_result and (
            technical_result.indicators.trend_regime == "bearish"
            or (
                technical_result.indicators.max_drawdown_pct is not None
                and technical_result.indicators.max_drawdown_pct <= -15.0
            )
        ):
            dd = technical_result.indicators.max_drawdown_pct
            args.append(
                DebateArgument(
                    id=f"BEAR-{len(args) + 1:03d}",
                    side="bear",
                    rank=len(args) + 1,
                    title="Technical weakness and drawdown risk",
                    claim=(
                        f"Technical regime is {technical_result.indicators.trend_regime}"
                        + (f" with max period drawdown of {dd:.2f}%." if dd is not None else ".")
                    ),
                    evidence_ids=tech_evs[:2],
                    assumptions=["Downward price momentum reflects institutional distribution."],
                    downside_mechanism="Trend breakdown can trigger further momentum selling.",
                    risk_nature="temporary",
                    strength=0.64,
                )
            )

        if news_result and news_result.overall_sentiment in ("negative", "mixed") and news_evs:
            args.append(
                DebateArgument(
                    id=f"BEAR-{len(args) + 1:03d}",
                    side="bear",
                    rank=len(args) + 1,
                    title="Adverse or mixed news flow",
                    claim=news_result.summary,
                    evidence_ids=news_evs[:2],
                    assumptions=["Negative news items carry material financial consequences."],
                    downside_mechanism=(
                        "Sentiment headwinds or regulatory actions weigh on multiples."
                    ),
                    risk_nature="uncertain",
                    strength=0.62,
                )
            )

        if not args:
            args.append(
                DebateArgument(
                    id="BEAR-001",
                    side="bear",
                    rank=1,
                    title="Missing data and valuation / execution uncertainty",
                    claim=(
                        f"Incomplete disclosures or missing financial fields for {company_name} "
                        f"({ticker}) limit downside visibility."
                    ),
                    evidence_ids=[ev.id for ev in evidence[:2]],
                    assumptions=["Unobserved risks may exist outside retrieved public snippets."],
                    downside_mechanism="Information gaps increase surprise risk around earnings.",
                    risk_nature="uncertain",
                    strength=0.45,
                )
            )

        return args[:4]
