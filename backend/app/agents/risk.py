from app.schemas.agents import (
    CompetitorAnalysisResult,
    FinancialAnalysisResult,
    NewsAnalysisResult,
    TechnicalAnalysisResult,
)
from app.schemas.contradiction import Contradiction
from app.schemas.evidence import EvidenceItem
from app.schemas.report import Catalyst, RiskItem


class RiskAgent:
    """Extracts categorized risks and material catalysts from verified evidence."""

    AGENT_NAME = "RiskAgent"

    def analyze(
        self,
        company_name: str,
        ticker: str,
        financial_result: FinancialAnalysisResult | None,
        news_result: NewsAnalysisResult | None,
        technical_result: TechnicalAnalysisResult | None,
        competitor_result: CompetitorAnalysisResult | None,
        contradictions: list[Contradiction],
        evidence: list[EvidenceItem],
    ) -> tuple[list[RiskItem], list[Catalyst]]:
        risks: list[RiskItem] = []
        catalysts: list[Catalyst] = []

        fin_evs = [ev.id for ev in evidence if ev.agent_name == "FinancialAgent"]
        news_evs = [ev.id for ev in evidence if ev.agent_name == "NewsAgent"]
        tech_evs = [ev.id for ev in evidence if ev.agent_name == "TechnicalAgent"]
        peer_evs = [ev.id for ev in evidence if ev.agent_name == "CompetitorAgent"]

        # Financial risks
        if financial_result and financial_result.metrics:
            m = financial_result.metrics
            if m.debt_to_equity is not None and m.debt_to_equity > 100:
                risks.append(
                    RiskItem(
                        id=f"RISK-{len(risks) + 1:03d}",
                        category="financial",
                        severity="high" if m.debt_to_equity > 200 else "medium",
                        title="Elevated financial leverage",
                        description=f"Debt-to-equity stands at {m.debt_to_equity:.2f}.",
                        evidence_ids=fin_evs[:2],
                        mitigant_or_watchpoint="Monitor interest coverage and debt reduction pace.",
                    )
                )
            if (m.free_cash_flow is not None and m.free_cash_flow < 0) or (
                m.operating_margin is not None and m.operating_margin < 0
            ):
                risks.append(
                    RiskItem(
                        id=f"RISK-{len(risks) + 1:03d}",
                        category="financial",
                        severity="high",
                        title="Negative cash flow or operating margin pressure",
                        description=financial_result.health_assessment,
                        evidence_ids=fin_evs[:3],
                        mitigant_or_watchpoint=(
                            "Track quarterly margin recovery and capex discipline."
                        ),
                    )
                )

        # Market / volatility risks
        if technical_result:
            ind = technical_result.indicators
            if (
                ind.volatility_30d_annualized is not None and ind.volatility_30d_annualized >= 35.0
            ) or (ind.max_drawdown_pct is not None and ind.max_drawdown_pct <= -15.0):
                risks.append(
                    RiskItem(
                        id=f"RISK-{len(risks) + 1:03d}",
                        category="market",
                        severity="medium",
                        title="Elevated price volatility and drawdown",
                        description=(
                            f"30d annualized vol={ind.volatility_30d_annualized}%, "
                            f"max drawdown={ind.max_drawdown_pct}%."
                        ),
                        evidence_ids=tech_evs[:2],
                        mitigant_or_watchpoint="Watch trend stabilization above SMA-20/SMA-50.",
                    )
                )

        # Regulatory / Governance / Business risks from news
        if news_result:
            for ev in news_result.events:
                if ev.event_type in ("regulatory", "governance") and ev.direction in (
                    "negative",
                    "mixed",
                    "neutral",
                ):
                    risks.append(
                        RiskItem(
                            id=f"RISK-{len(risks) + 1:03d}",
                            category=ev.event_type,  # type: ignore[arg-type]
                            severity="high" if ev.importance == "high" else "medium",
                            title=ev.title[:100],
                            description=ev.fact_summary,
                            evidence_ids=news_evs[:2],
                            mitigant_or_watchpoint=(
                                "Verify official company/regulatory disclosures."
                            ),
                        )
                    )
                elif ev.event_type in (
                    "earnings",
                    "contract",
                    "product_launch",
                    "m_and_a",
                    "regulatory",
                ):
                    cat_type = (
                        "industry" if ev.event_type == "macro_industry" else ev.event_type
                    )
                    catalysts.append(
                        Catalyst(
                            id=f"CAT-{len(catalysts) + 1:03d}",
                            category=cat_type,  # type: ignore[arg-type]
                            title=ev.title[:100],
                            description=ev.fact_summary,
                            expected_timeframe="Near-to-medium term",
                            evidence_ids=news_evs[:2],
                        )
                    )

        # Competitive / Business risk
        if competitor_result and competitor_result.peers:
            risks.append(
                RiskItem(
                    id=f"RISK-{len(risks) + 1:03d}",
                    category="business",
                    severity="low",
                    title="Competitive pressure across sector peers",
                    description=competitor_result.summary,
                    evidence_ids=peer_evs[:2],
                    mitigant_or_watchpoint="Compare quarterly market share and margin spreads.",
                )
            )

        # Unresolved contradiction / data-completeness risk
        if contradictions:
            risks.append(
                RiskItem(
                    id=f"RISK-{len(risks) + 1:03d}",
                    category="concentration",
                    severity="medium",
                    title="Unresolved analytical contradictions in available evidence",
                    description=(
                        f"{len(contradictions)} cross-source or cross-agent conflict(s) detected "
                        f"for {company_name} ({ticker})."
                    ),
                    evidence_ids=contradictions[0].evidence_ids,
                    mitigant_or_watchpoint=(
                        "Resolve flagged contradictions before sizing conviction."
                    ),
                )
            )

        return risks[:8], catalysts[:6]
