from pydantic import BaseModel

from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.agents import AgentFinding, FinancialAnalysisResult
from app.schemas.data_layer import CompanyProfile, MarketDataBundle


class _FinancialSynthesis(BaseModel):
    summary: str
    health_assessment: str
    uncertainty_notes: list[str]


class FinancialAgent:
    """Analyzes financial statements, margins, leverage, cash flow, and valuation."""

    AGENT_NAME = "FinancialAgent"

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or get_llm_client()

    async def analyze(
        self, profile: CompanyProfile, market_data: MarketDataBundle
    ) -> FinancialAnalysisResult:
        fin = market_data.financials
        findings: list[AgentFinding] = []
        missing_data = list(market_data.missing_fields)
        uncertainty_notes: list[str] = []
        source_name = market_data.source_name
        source_url = market_data.source_url
        source_date = market_data.retrieved_at

        def _add_fact(
            idx: int,
            metric_name: str,
            value: float | None,
            unit: str | None,
            statement: str,
        ) -> None:
            if value is None:
                return
            findings.append(
                AgentFinding(
                    id=f"fin-fact-{idx}",
                    agent_name=self.AGENT_NAME,
                    claim_type="FACT",
                    statement=statement,
                    metric_name=metric_name,
                    metric_value=value,
                    unit=unit,
                    source_name=source_name,
                    source_url=source_url,
                    source_date=source_date,
                    confidence=0.9,
                )
            )

        if fin is not None:
            currency = fin.currency or market_data.currency or ""
            _add_fact(
                1,
                "revenue",
                fin.revenue,
                currency,
                f"Trailing revenue is {fin.revenue:,.2f} {currency}."
                if fin.revenue is not None
                else "",
            )
            _add_fact(
                2,
                "net_income",
                fin.net_income,
                currency,
                f"Trailing net income is {fin.net_income:,.2f} {currency}."
                if fin.net_income is not None
                else "",
            )
            _add_fact(
                3,
                "operating_margin",
                round(fin.operating_margin * 100, 2) if fin.operating_margin is not None else None,
                "%",
                f"Operating margin is {fin.operating_margin * 100:.2f}%."
                if fin.operating_margin is not None
                else "",
            )
            _add_fact(
                4,
                "profit_margin",
                round(fin.profit_margin * 100, 2) if fin.profit_margin is not None else None,
                "%",
                f"Net profit margin is {fin.profit_margin * 100:.2f}%."
                if fin.profit_margin is not None
                else "",
            )
            _add_fact(
                5,
                "debt_to_equity",
                fin.debt_to_equity,
                "ratio",
                f"Debt-to-equity is {fin.debt_to_equity:.2f}."
                if fin.debt_to_equity is not None
                else "",
            )
            _add_fact(
                6,
                "free_cash_flow",
                fin.free_cash_flow,
                currency,
                f"Free cash flow is {fin.free_cash_flow:,.2f} {currency}."
                if fin.free_cash_flow is not None
                else "",
            )
            _add_fact(
                7,
                "pe_trailing",
                fin.pe_trailing,
                "x",
                f"Trailing P/E ratio is {fin.pe_trailing:.2f}x."
                if fin.pe_trailing is not None
                else "",
            )

            if fin.total_cash is not None and fin.total_debt not in (None, 0):
                coverage = round(fin.total_cash / fin.total_debt, 3)
                findings.append(
                    AgentFinding(
                        id="fin-calc-cash-debt",
                        agent_name=self.AGENT_NAME,
                        claim_type="CALCULATION",
                        statement=(
                            f"Cash-to-total-debt ratio = {fin.total_cash:,.2f} / "
                            f"{fin.total_debt:,.2f} = {coverage:.3f}x."
                        ),
                        metric_name="cash_to_debt_ratio",
                        metric_value=coverage,
                        unit="x",
                        source_name=source_name,
                        source_url=source_url,
                        source_date=source_date,
                        confidence=0.88,
                    )
                )
        else:
            uncertainty_notes.append("No structured TTM financial snapshot available.")

        annual = market_data.annual_financials
        if len(annual) >= 2:
            latest_yr, prev_yr = annual[0], annual[1]
            if latest_yr.revenue is not None and prev_yr.revenue not in (None, 0):
                rev_yoy = round(
                    ((latest_yr.revenue - prev_yr.revenue) / abs(prev_yr.revenue)) * 100, 2
                )
                findings.append(
                    AgentFinding(
                        id="fin-calc-rev-yoy",
                        agent_name=self.AGENT_NAME,
                        claim_type="CALCULATION",
                        statement=(
                            f"Annual revenue YoY change ({prev_yr.period} -> {latest_yr.period}) "
                            f"= {rev_yoy:+.2f}%."
                        ),
                        metric_name="annual_revenue_yoy_pct",
                        metric_value=rev_yoy,
                        unit="%",
                        source_name=source_name,
                        source_url=source_url,
                        source_date=source_date,
                        confidence=0.88,
                    )
                )
            if latest_yr.net_income is not None and prev_yr.net_income not in (None, 0):
                ni_yoy = round(
                    ((latest_yr.net_income - prev_yr.net_income) / abs(prev_yr.net_income)) * 100,
                    2,
                )
                findings.append(
                    AgentFinding(
                        id="fin-calc-ni-yoy",
                        agent_name=self.AGENT_NAME,
                        claim_type="CALCULATION",
                        statement=(
                            f"Annual net income YoY change ({prev_yr.period} -> "
                            f"{latest_yr.period}) = {ni_yoy:+.2f}%."
                        ),
                        metric_name="annual_net_income_yoy_pct",
                        metric_value=ni_yoy,
                        unit="%",
                        source_name=source_name,
                        source_url=source_url,
                        source_date=source_date,
                        confidence=0.88,
                    )
                )
        else:
            uncertainty_notes.append(
                "Fewer than 2 annual financial periods available for YoY calculation."
            )

        if missing_data:
            uncertainty_notes.append(
                f"Missing fields from market provider: {', '.join(missing_data)}."
            )

        llm_used = False
        summary = ""
        health_assessment = "Insufficient financial data for full health assessment."

        if self.llm_client.is_configured and findings:
            facts_text = "\n".join(f"- [{f.claim_type}] {f.statement}" for f in findings)
            synthesis = await self.llm_client.generate_structured(
                system_prompt=(
                    "You are FinancialAgent for The Research Desk. Synthesize ONLY from the "
                    "provided facts and calculations. Never invent numbers or citations."
                ),
                user_prompt=(
                    f"Company: {profile.name} ({profile.ticker})\n"
                    f"Facts & Calculations:\n{facts_text}\n"
                    f"Missing data: {missing_data}\n"
                    "Provide a concise financial summary, overall health_assessment, and "
                    "uncertainty_notes."
                ),
                response_model=_FinancialSynthesis,
            )
            if synthesis is not None:
                llm_used = True
                summary = synthesis.summary
                health_assessment = synthesis.health_assessment
                uncertainty_notes.extend(synthesis.uncertainty_notes)

        if not summary:
            summary, health_assessment = self._deterministic_synthesis(profile, fin, findings)

        if findings:
            findings.append(
                AgentFinding(
                    id="fin-interp-1",
                    agent_name=self.AGENT_NAME,
                    claim_type="INTERPRETATION",
                    statement=health_assessment,
                    source_name=source_name,
                    source_url=source_url,
                    source_date=source_date,
                    confidence=0.7 if not missing_data else 0.55,
                )
            )

        return FinancialAnalysisResult(
            ticker=profile.ticker,
            company_name=profile.name,
            summary=summary,
            health_assessment=health_assessment,
            metrics=fin,
            findings=findings,
            missing_data=missing_data,
            uncertainty_notes=list(dict.fromkeys(uncertainty_notes)),
            llm_used=llm_used,
        )

    @staticmethod
    def _deterministic_synthesis(
        profile: CompanyProfile, fin: object, findings: list[AgentFinding]
    ) -> tuple[str, str]:
        if not findings:
            return (
                f"No structured financial metrics were available for "
                f"{profile.name} ({profile.ticker}).",
                "Insufficient data to assess financial health.",
            )
        highlights = "; ".join(f.statement for f in findings[:4])
        op_margin = getattr(fin, "operating_margin", None)
        fcf = getattr(fin, "free_cash_flow", None)
        dte = getattr(fin, "debt_to_equity", None)

        health_parts: list[str] = []
        if op_margin is not None:
            health_parts.append(
                "positive operating profitability" if op_margin > 0 else "operating margin pressure"
            )
        if fcf is not None:
            health_parts.append("positive free cash flow" if fcf > 0 else "negative free cash flow")
        if dte is not None:
            health_parts.append(
                "elevated leverage" if dte > 150 else "manageable balance-sheet leverage"
            )
        health = (
            f"Financial profile indicates {', '.join(health_parts)}."
            if health_parts
            else "Partial financial profile retrieved; key profitability or leverage "
            "fields missing."
        )
        return f"{profile.name} ({profile.ticker}): {highlights}", health
