from datetime import UTC, datetime, timedelta

from pydantic import BaseModel

from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.agents import (
    AgentFinding,
    CompetitorAnalysisResult,
    FinancialAnalysisResult,
    NewsAnalysisResult,
    TechnicalAnalysisResult,
)
from app.schemas.contradiction import Contradiction
from app.schemas.evidence import EvidenceItem


class _LLMContradictions(BaseModel):
    contradictions: list[Contradiction]


class ContradictionAgent:
    """Detects cross-agent, metric-vs-narrative, numerical, and freshness conflicts."""

    AGENT_NAME = "ContradictionAgent"

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or get_llm_client()

    async def detect(
        self,
        financial_result: FinancialAnalysisResult | None,
        news_result: NewsAnalysisResult | None,
        technical_result: TechnicalAnalysisResult | None,
        competitor_result: CompetitorAnalysisResult | None,
        evidence: list[EvidenceItem],
        all_findings: list[AgentFinding],
    ) -> list[Contradiction]:
        conflicts: list[Contradiction] = []
        counter = 0

        def _next_id() -> str:
            nonlocal counter
            counter += 1
            return f"CONTRA-{counter:03d}"

        valid_ev_ids = {ev.id for ev in evidence}

        def _ev_for_agent(agent_name: str, metric_name: str | None = None) -> list[str]:
            ids: list[str] = []
            for f in all_findings:
                if f.agent_name != agent_name:
                    continue
                if metric_name is not None and f.metric_name != metric_name:
                    continue
                ids.extend(f.evidence_ids)
            return list(dict.fromkeys(eid for eid in ids if eid in valid_ev_ids))

        def _find_metric(agent_name: str, metric_name: str) -> AgentFinding | None:
            for f in all_findings:
                if f.agent_name == agent_name and f.metric_name == metric_name:
                    return f
            return None

        # 1. Narrative vs Metric: News sentiment vs Financial growth / profitability
        rev_yoy = _find_metric("FinancialAgent", "annual_revenue_yoy_pct")
        ni_yoy = _find_metric("FinancialAgent", "annual_net_income_yoy_pct")
        if news_result is not None and financial_result is not None:
            fin_metrics = financial_result.metrics
            if news_result.overall_sentiment == "positive":
                if (
                    rev_yoy is not None
                    and isinstance(rev_yoy.metric_value, (int, float))
                    and rev_yoy.metric_value < 0
                ):
                    conflicts.append(
                        Contradiction(
                            id=_next_id(),
                            contradiction_type="narrative_vs_metric",
                            severity="high",
                            status="unresolved",
                            title="Positive news narrative vs declining annual revenue",
                            agent_a="NewsAgent",
                            agent_b="FinancialAgent",
                            claim_a=news_result.summary,
                            claim_b=rev_yoy.statement,
                            evidence_ids=list(
                                dict.fromkeys(
                                    _ev_for_agent("NewsAgent")[:3] + rev_yoy.evidence_ids
                                )
                            ),
                            explanation=(
                                "Recent headlines carry a positive tone, but annual reported "
                                f"revenue declined ({rev_yoy.metric_value:+.2f}% YoY)."
                            ),
                            investigation_question=(
                                "Is positive news reflecting forward catalysts not yet visible "
                                "in trailing annual revenue, or is headline optimism overstated?"
                            ),
                        )
                    )
                elif fin_metrics is not None and (
                    (fin_metrics.free_cash_flow is not None and fin_metrics.free_cash_flow < 0)
                    or (
                        fin_metrics.operating_margin is not None
                        and fin_metrics.operating_margin < 0
                    )
                ):
                    conflicts.append(
                        Contradiction(
                            id=_next_id(),
                            contradiction_type="narrative_vs_metric",
                            severity="medium",
                            status="unresolved",
                            title="Positive news tone vs weak cash flow / operating margin",
                            agent_a="NewsAgent",
                            agent_b="FinancialAgent",
                            claim_a=news_result.summary,
                            claim_b=financial_result.health_assessment,
                            evidence_ids=list(
                                dict.fromkeys(
                                    _ev_for_agent("NewsAgent")[:3]
                                    + _ev_for_agent("FinancialAgent")[:3]
                                )
                            ),
                            explanation=(
                                "News sentiment is positive while trailing operating margin "
                                "or free cash flow is negative."
                            ),
                            investigation_question=(
                                "Are current capital expenditures or one-time items depressing "
                                "cash flow/margins despite favorable operational news?"
                            ),
                        )
                    )
            elif news_result.overall_sentiment == "negative":
                if (
                    rev_yoy is not None
                    and isinstance(rev_yoy.metric_value, (int, float))
                    and rev_yoy.metric_value > 5
                    and ni_yoy is not None
                    and isinstance(ni_yoy.metric_value, (int, float))
                    and ni_yoy.metric_value > 5
                ):
                    conflicts.append(
                        Contradiction(
                            id=_next_id(),
                            contradiction_type="narrative_vs_metric",
                            severity="medium",
                            status="unresolved",
                            title="Negative news sentiment vs strong historical financial growth",
                            agent_a="NewsAgent",
                            agent_b="FinancialAgent",
                            claim_a=news_result.summary,
                            claim_b=f"{rev_yoy.statement} {ni_yoy.statement}",
                            evidence_ids=list(
                                dict.fromkeys(
                                    _ev_for_agent("NewsAgent")[:3]
                                    + rev_yoy.evidence_ids
                                    + ni_yoy.evidence_ids
                                )
                            ),
                            explanation=(
                                "Recent news sentiment is negative even though trailing annual "
                                "revenue and net income grew >5% YoY."
                            ),
                            investigation_question=(
                                "Do recent negative headlines signal an inflection point that "
                                "trailing financials have not yet captured?"
                            ),
                        )
                    )

        # 2. Interpretation Disagreement: Technical regime vs News sentiment
        if technical_result is not None and news_result is not None:
            regime = technical_result.indicators.trend_regime
            sentiment = news_result.overall_sentiment
            if (regime == "bullish" and sentiment == "negative") or (
                regime == "bearish" and sentiment == "positive"
            ):
                conflicts.append(
                    Contradiction(
                        id=_next_id(),
                        contradiction_type="interpretation_disagreement",
                        severity="medium",
                        status="unresolved",
                        title=(
                            f"Technical trend ({regime}) diverges from "
                            f"news sentiment ({sentiment})"
                        ),
                        agent_a="TechnicalAgent",
                        agent_b="NewsAgent",
                        claim_a=technical_result.summary,
                        claim_b=news_result.summary,
                        evidence_ids=list(
                            dict.fromkeys(
                                _ev_for_agent("TechnicalAgent")[:2]
                                + _ev_for_agent("NewsAgent")[:2]
                            )
                        ),
                        explanation=(
                            f"Price action indicates a {regime} technical regime while "
                            f"recent news coverage leans {sentiment}."
                        ),
                        investigation_question=(
                            "Is price action lagging fundamental news developments, or is the "
                            "market discounting the headlines?"
                        ),
                    )
                )

        # 3. Numerical Conflict: TTM revenue_growth vs Annual YoY revenue growth
        if (
            financial_result is not None
            and financial_result.metrics is not None
            and financial_result.metrics.revenue_growth is not None
            and rev_yoy is not None
            and isinstance(rev_yoy.metric_value, (int, float))
        ):
            ttm_pct = round(financial_result.metrics.revenue_growth * 100.0, 2)
            diff = abs(ttm_pct - float(rev_yoy.metric_value))
            if diff >= 10.0:
                conflicts.append(
                    Contradiction(
                        id=_next_id(),
                        contradiction_type="numerical_conflict",
                        severity="medium",
                        status="partially_explained",
                        title="TTM quote revenue growth diverges from annual statement YoY growth",
                        agent_a="FinancialAgent (TTM Quote)",
                        agent_b="FinancialAgent (Annual Statement)",
                        claim_a=f"Quote TTM revenue growth is {ttm_pct:+.2f}%.",
                        claim_b=rev_yoy.statement,
                        evidence_ids=rev_yoy.evidence_ids,
                        explanation=(
                            f"TTM revenue growth ({ttm_pct:+.2f}%) differs by {diff:.2f} "
                            f"percentage points from annual YoY growth "
                            f"({rev_yoy.metric_value:+.2f}%)."
                        ),
                        investigation_question=(
                            "Did recent quarterly acceleration/deceleration or fiscal-calendar "
                            "restatements cause the TTM-vs-annual growth gap?"
                        ),
                    )
                )

        # 4. Stale / Missing Date Conflict
        now = datetime.now(UTC)
        stale_cutoff = now - timedelta(days=45)
        undated_news = [
            ev for ev in evidence if ev.evidence_type == "news" and ev.source_date is None
        ]
        stale_news = [
            ev
            for ev in evidence
            if ev.evidence_type == "news"
            and ev.source_date is not None
            and ev.source_date < stale_cutoff
        ]
        if undated_news or stale_news:
            affected = (undated_news + stale_news)[:3]
            conflicts.append(
                Contradiction(
                    id=_next_id(),
                    contradiction_type="stale_vs_current_data",
                    severity="low",
                    status="unresolved",
                    title="News timeliness gap relative to current market quote",
                    agent_a="NewsAgent",
                    agent_b="TechnicalAgent",
                    claim_a=(
                        f"{len(undated_news)} undated and {len(stale_news)} >45-day-old news "
                        "evidence items present."
                    ),
                    claim_b=(
                        "Market and technical indicators reflect latest trading session prices."
                    ),
                    evidence_ids=[ev.id for ev in affected],
                    explanation=(
                        "Some news evidence lacks publication dates or predates the last 45 days, "
                        "creating a temporal mismatch against live price metrics."
                    ),
                    investigation_question=(
                        "Are older or undated articles still relevant to the current valuation?"
                    ),
                )
            )

        # Optional LLM pass for deeper semantic contradictions (strictly grounded to valid IDs)
        if self.llm_client.is_configured and evidence:
            ev_lines = "\n".join(
                f"- [{ev.id}] ({ev.agent_name}, {ev.claim_type}): {ev.claim}"
                for ev in evidence[:20]
            )
            llm_res = await self.llm_client.generate_structured(
                system_prompt=(
                    "You are ContradictionAgent for The Research Desk. Identify genuine "
                    "conflicts between the listed evidence items. Only cite IDs from the list."
                ),
                user_prompt=(
                    f"Evidence:\n{ev_lines}\n"
                    f"Already detected titles: {[c.title for c in conflicts]}\n"
                    "Return any additional non-duplicate contradictions."
                ),
                response_model=_LLMContradictions,
            )
            if llm_res is not None:
                existing_titles = {c.title.lower() for c in conflicts}
                for item in llm_res.contradictions:
                    if item.title.lower() in existing_titles:
                        continue
                    filtered_ids = [eid for eid in item.evidence_ids if eid in valid_ev_ids]
                    conflicts.append(
                        item.model_copy(
                            update={"id": _next_id(), "evidence_ids": filtered_ids}
                        )
                    )

        return conflicts
