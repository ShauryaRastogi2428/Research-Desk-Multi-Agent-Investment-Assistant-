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
from app.schemas.debate import DebateArgument, JudgeVerdict
from app.schemas.evidence import EvidenceItem
from app.schemas.report import Catalyst, Hypothesis, ResearchThesis, RiskItem


class _ThesisLLMOutput(BaseModel):
    executive_summary: str
    thesis_statement: str
    open_questions: list[str]


class ThesisAgent:
    """Synthesizes verified facts, calculations, debate, and risks into a traceable thesis."""

    AGENT_NAME = "ThesisAgent"

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or get_llm_client()

    async def synthesize(
        self,
        company_name: str,
        ticker: str,
        research_horizon: str,
        financial_result: FinancialAnalysisResult | None,
        news_result: NewsAnalysisResult | None,
        technical_result: TechnicalAnalysisResult | None,
        competitor_result: CompetitorAnalysisResult | None,
        evidence: list[EvidenceItem],
        all_findings: list[AgentFinding],
        contradictions: list[Contradiction],
        bull_arguments: list[DebateArgument],
        bear_arguments: list[DebateArgument],
        judge_verdict: JudgeVerdict | None,
        risks: list[RiskItem],
        catalysts: list[Catalyst],
    ) -> ResearchThesis:
        fact_highlights = [
            f"FACT: {f.statement} [{', '.join(f.evidence_ids)}]"
            for f in all_findings
            if f.claim_type == "FACT" and f.evidence_ids
        ][:6]
        calc_highlights = [
            f"CALCULATION: {f.statement} [{', '.join(f.evidence_ids)}]"
            for f in all_findings
            if f.claim_type == "CALCULATION" and f.evidence_ids
        ][:6]
        interp_highlights = [
            f"INTERPRETATION: {f.statement}"
            for f in all_findings
            if f.claim_type == "INTERPRETATION"
        ][:4]

        hypotheses = self._build_hypotheses(
            company_name, ticker, bull_arguments, bear_arguments, contradictions
        )

        open_questions = [c.investigation_question for c in contradictions[:4]]
        if judge_verdict and judge_verdict.unresolved_issues:
            for issue in judge_verdict.unresolved_issues[:3]:
                if issue not in open_questions:
                    open_questions.append(issue)

        key_evidence_ids = list(
            dict.fromkeys(
                eid
                for arg in (bull_arguments + bear_arguments)
                for eid in arg.evidence_ids
            )
        )[:10]
        if not key_evidence_ids:
            key_evidence_ids = [ev.id for ev in evidence[:8]]

        llm_used = False
        executive_summary = ""
        thesis_statement = ""

        if self.llm_client.is_configured and evidence:
            llm_out = await self.llm_client.generate_structured(
                system_prompt=(
                    "You are ThesisAgent for The Research Desk. Synthesize a balanced, "
                    "evidence-grounded research thesis. Never invent numbers, never promise "
                    "returns, and preserve unresolved contradictions."
                ),
                user_prompt=(
                    f"Company: {company_name} ({ticker}), Horizon: {research_horizon}\n"
                    "Facts:\n" + "\n".join(fact_highlights) + "\n"
                    "Calculations:\n" + "\n".join(calc_highlights) + "\n"
                    f"Judge Verdict: {judge_verdict.summary if judge_verdict else 'N/A'}\n"
                    f"Risks count: {len(risks)}, Catalysts count: {len(catalysts)}\n"
                    f"Contradictions: {[c.title for c in contradictions]}"
                ),
                response_model=_ThesisLLMOutput,
            )
            if llm_out is not None:
                llm_used = True
                executive_summary = llm_out.executive_summary
                thesis_statement = llm_out.thesis_statement
                if llm_out.open_questions:
                    open_questions = llm_out.open_questions

        if not executive_summary:
            verdict_text = (
                judge_verdict.summary
                if judge_verdict is not None
                else "Debate adjudication unavailable."
            )
            executive_summary = (
                f"Research investigation of {company_name} ({ticker}) synthesized "
                f"{len(evidence)} evidence item(s), {len(contradictions)} contradiction(s), "
                f"{len(risks)} risk(s), and {len(catalysts)} catalyst(s). {verdict_text}"
            )

        if not thesis_statement:
            side = judge_verdict.stronger_side if judge_verdict else "balanced"
            thesis_statement = (
                f"THESIS: Current evidence for {company_name} ({ticker}) leans '{side}' "
                f"over a {research_horizon.replace('_', ' ')} horizon, subject to resolving "
                f"{len(open_questions)} open question(s) and monitoring "
                f"{len(risks)} identified risk(s)."
            )

        return ResearchThesis(
            company_name=company_name,
            ticker=ticker,
            research_horizon=research_horizon,
            executive_summary=executive_summary,
            fact_highlights=fact_highlights,
            calculation_highlights=calc_highlights,
            interpretation_highlights=interp_highlights,
            thesis_statement=thesis_statement,
            hypotheses=hypotheses,
            key_evidence_ids=key_evidence_ids,
            open_questions=open_questions,
            llm_used=llm_used,
        )

    @staticmethod
    def _build_hypotheses(
        company_name: str,
        ticker: str,
        bull_arguments: list[DebateArgument],
        bear_arguments: list[DebateArgument],
        contradictions: list[Contradiction],
    ) -> list[Hypothesis]:
        hypotheses: list[Hypothesis] = []
        if bull_arguments:
            top_bull = bull_arguments[0]
            opposing = bear_arguments[0].evidence_ids if bear_arguments else []
            verdict = "challenged" if contradictions else "supported"
            hypotheses.append(
                Hypothesis(
                    id="HYP-001",
                    statement=(
                        f"{company_name} ({ticker}) thesis driver: {top_bull.title} — "
                        f"{top_bull.claim}"
                    ),
                    supporting_evidence_ids=top_bull.evidence_ids,
                    opposing_evidence_ids=opposing,
                    verdict=verdict,  # type: ignore[arg-type]
                    unresolved_questions=[c.investigation_question for c in contradictions[:2]],
                )
            )
        if bear_arguments:
            top_bear = bear_arguments[0]
            hypotheses.append(
                Hypothesis(
                    id=f"HYP-{len(hypotheses) + 1:03d}",
                    statement=f"Downside risk hypothesis: {top_bear.title} — {top_bear.claim}",
                    supporting_evidence_ids=top_bear.evidence_ids,
                    opposing_evidence_ids=bull_arguments[0].evidence_ids if bull_arguments else [],
                    verdict="inconclusive" if contradictions else "supported",
                    unresolved_questions=[top_bear.downside_mechanism or "Monitor next filing."],
                )
            )
        return hypotheses
