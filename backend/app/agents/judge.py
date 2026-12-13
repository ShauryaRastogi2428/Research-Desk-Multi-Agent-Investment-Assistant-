from pydantic import BaseModel

from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.contradiction import Contradiction
from app.schemas.debate import DebateArgument, JudgeVerdict
from app.schemas.evidence import EvidenceItem


class _JudgeLLMOutput(BaseModel):
    stronger_side: str
    summary: str
    unresolved_issues: list[str]
    uncertainty_preserved: str


class JudgeAgent:
    """Neutral reviewer comparing Bull and Bear evidence quality and contradictions."""

    AGENT_NAME = "JudgeAgent"

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or get_llm_client()

    async def adjudicate(
        self,
        company_name: str,
        ticker: str,
        bull_arguments: list[DebateArgument],
        bear_arguments: list[DebateArgument],
        contradictions: list[Contradiction],
        evidence: list[EvidenceItem],
    ) -> JudgeVerdict:
        ev_map = {ev.id: ev for ev in evidence}

        def _score_side(args: list[DebateArgument]) -> tuple[float, list[str]]:
            if not args:
                return 0.0, []
            weak: list[str] = []
            weighted_scores: list[float] = []
            for arg in args:
                valid_refs = [ev_map[eid] for eid in arg.evidence_ids if eid in ev_map]
                if not valid_refs:
                    weak.append(f"[{arg.id}] {arg.title} lacks direct evidence citations.")
                    weighted_scores.append(arg.strength * 0.35)
                else:
                    avg_rel = sum(ev.reliability for ev in valid_refs) / len(valid_refs)
                    weighted_scores.append(arg.strength * (0.5 + 0.5 * avg_rel))
            return round(sum(weighted_scores) / len(weighted_scores), 3), weak

        bull_score, bull_weak = _score_side(bull_arguments)
        bear_score, bear_weak = _score_side(bear_arguments)
        unsupported = bull_weak + bear_weak

        if len(evidence) < 2:
            stronger_side = "insufficient_evidence"
        elif abs(bull_score - bear_score) < 0.08:
            stronger_side = "balanced"
        elif bull_score > bear_score:
            stronger_side = "bull"
        else:
            stronger_side = "bear"

        unresolved_issues = [
            f"[{c.id}] {c.title}: {c.investigation_question}"
            for c in contradictions
            if c.status == "unresolved"
        ]

        strongest_bull_ids = [
            a.id for a in sorted(bull_arguments, key=lambda x: x.strength, reverse=True)[:2]
        ]
        strongest_bear_ids = [
            a.id for a in sorted(bear_arguments, key=lambda x: x.strength, reverse=True)[:2]
        ]

        uncertainty_preserved = (
            f"{len(unresolved_issues)} unresolved contradiction(s) remain; "
            "this verdict evaluates evidence quality rather than predicting future stock returns."
        )
        summary = (
            f"For {company_name} ({ticker}), evidence-weighted debate score is "
            f"Bull={bull_score:.2f} vs Bear={bear_score:.2f} ({stronger_side})."
        )
        llm_used = False

        if self.llm_client.is_configured and (bull_arguments or bear_arguments):
            bull_txt = "\n".join(
                f"- [{a.id}] (strength={a.strength}, ev={a.evidence_ids}): {a.claim}"
                for a in bull_arguments
            )
            bear_txt = "\n".join(
                f"- [{a.id}] (strength={a.strength}, ev={a.evidence_ids}): {a.claim}"
                for a in bear_arguments
            )
            llm_out = await self.llm_client.generate_structured(
                system_prompt=(
                    "You are JudgeAgent for The Research Desk. Compare Bull and Bear evidence "
                    "objectively. Preserve uncertainty and do NOT issue BUY/SELL advice."
                ),
                user_prompt=(
                    f"Company: {company_name} ({ticker})\n"
                    f"Bull (score={bull_score}):\n{bull_txt}\n"
                    f"Bear (score={bear_score}):\n{bear_txt}\n"
                    f"Unresolved contradictions: {unresolved_issues}"
                ),
                response_model=_JudgeLLMOutput,
            )
            if llm_out is not None:
                llm_used = True
                summary = llm_out.summary
                uncertainty_preserved = llm_out.uncertainty_preserved
                if llm_out.unresolved_issues:
                    unresolved_issues = llm_out.unresolved_issues
                if llm_out.stronger_side in {
                    "bull",
                    "bear",
                    "balanced",
                    "insufficient_evidence",
                }:
                    stronger_side = llm_out.stronger_side

        return JudgeVerdict(
            stronger_side=stronger_side,  # type: ignore[arg-type]
            summary=summary,
            bull_evidence_score=bull_score,
            bear_evidence_score=bear_score,
            strongest_bull_ids=strongest_bull_ids,
            strongest_bear_ids=strongest_bear_ids,
            unsupported_or_weak_claims=unsupported,
            unresolved_issues=unresolved_issues,
            uncertainty_preserved=uncertainty_preserved,
            llm_used=llm_used,
        )
