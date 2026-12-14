from datetime import UTC, datetime, timedelta

from app.schemas.agents import (
    AgentFinding,
    CompetitorAnalysisResult,
    FinancialAnalysisResult,
    NewsAnalysisResult,
    TechnicalAnalysisResult,
)
from app.schemas.contradiction import Contradiction
from app.schemas.evidence import EvidenceItem, EvidenceSummary
from app.schemas.report import ConfidenceBreakdown, ConfidenceDimension
from app.schemas.research import CompletenessReport


class ConfidenceScorer:
    """Computes a transparent 0-100 Research Confidence Score across 6 dimensions."""

    def score(
        self,
        completeness: CompletenessReport | None,
        evidence: list[EvidenceItem],
        evidence_summary: EvidenceSummary | None,
        all_findings: list[AgentFinding],
        financial_result: FinancialAnalysisResult | None,
        news_result: NewsAnalysisResult | None,
        technical_result: TechnicalAnalysisResult | None,
        competitor_result: CompetitorAnalysisResult | None,
        contradictions: list[Contradiction],
    ) -> ConfidenceBreakdown:
        strong_points: list[str] = []
        weak_points: list[str] = []

        # 1. Evidence completeness (0-20)
        comp_ratio = completeness.completeness_ratio if completeness else 0.0
        missing_fin_count = len(financial_result.missing_data) if financial_result else 4
        comp_score = max(0.0, round(comp_ratio * 20.0 - min(6.0, missing_fin_count * 1.0), 1))
        if comp_score >= 15.0:
            strong_points.append("High specialist agent and data-field completeness.")
        else:
            weak_points.append(
                f"Incomplete coverage (completeness={comp_ratio:.0%}, "
                f"missing financial fields={missing_fin_count})."
            )

        # 2. Source quality (0-20)
        avg_rel = evidence_summary.average_reliability if evidence_summary else 0.0
        has_filing = any(ev.evidence_type == "filing" for ev in evidence)
        quality_score = min(20.0, round(avg_rel * 17.0 + (3.0 if has_filing else 0.0), 1))
        if has_filing:
            strong_points.append("Primary regulatory filing evidence is present.")
        else:
            weak_points.append("No primary SEC EDGAR filing attached (market/news sources only).")

        # 3. Data freshness (0-15)
        now = datetime.now(UTC)
        cutoff = now - timedelta(days=30)
        dated_items = [ev for ev in evidence if ev.source_date is not None]
        recent_items = [ev for ev in dated_items if ev.source_date and ev.source_date >= cutoff]
        if evidence:
            fresh_ratio = len(recent_items) / len(evidence)
            freshness_score = round(min(15.0, 5.0 + fresh_ratio * 10.0), 1)
        else:
            freshness_score = 0.0
        if freshness_score >= 11.0:
            strong_points.append("Majority of retrieved evidence is dated within 30 days.")
        else:
            weak_points.append(
                "Some evidence lacks explicit source dates or is older than 30 days."
            )

        # 4. Cross-source agreement (0-15)
        agreement_score = 15.0
        if technical_result and news_result:
            regime = technical_result.indicators.trend_regime
            sent = news_result.overall_sentiment
            if (regime == "bullish" and sent == "negative") or (
                regime == "bearish" and sent == "positive"
            ):
                agreement_score -= 6.0
                weak_points.append("Technical price regime diverges from recent news sentiment.")
        if competitor_result is None or not competitor_result.peers:
            agreement_score -= 3.0
            weak_points.append("Peer benchmarking data unavailable for cross-validation.")
        agreement_score = max(0.0, round(agreement_score, 1))
        if agreement_score >= 12.0:
            strong_points.append("Reasonable cross-source alignment across retrieved signals.")

        # 5. Calculation consistency (0-15)
        calc_count = sum(1 for f in all_findings if f.claim_type == "CALCULATION")
        num_conflicts = sum(
            1 for c in contradictions if c.contradiction_type == "numerical_conflict"
        )
        base_calc = 12.0 if calc_count >= 2 else 6.0
        adj_calc = 3.0 if num_conflicts == 0 else -4.0 * num_conflicts
        calc_score = min(15.0, max(0.0, round(base_calc + adj_calc, 1)))
        if calc_count >= 2 and num_conflicts == 0:
            strong_points.append("Quantitative calculations are internally consistent.")
        elif num_conflicts > 0:
            weak_points.append(f"{num_conflicts} numerical divergence(s) flagged for verification.")

        # 6. Contradiction burden (0-15)
        penalty = 0.0
        for c in contradictions:
            if c.status == "unresolved":
                penalty += 5.0 if c.severity == "high" else (3.0 if c.severity == "medium" else 1.5)
            else:
                penalty += 1.0
        contradiction_score = max(0.0, round(15.0 - penalty, 1))
        if penalty >= 4.0:
            weak_points.append(
                f"{len(contradictions)} unresolved contradiction(s) lower confidence."
            )
        elif not contradictions:
            strong_points.append("No material unresolved contradictions detected.")

        dimensions = [
            ConfidenceDimension(
                name="Evidence Completeness",
                score=comp_score,
                max_score=20.0,
                explanation=(
                    f"Agent ratio={comp_ratio:.2f}, missing financial fields={missing_fin_count}."
                ),
            ),
            ConfidenceDimension(
                name="Source Quality",
                score=quality_score,
                max_score=20.0,
                explanation=f"Average reliability={avg_rel:.2f}, primary_filing={has_filing}.",
            ),
            ConfidenceDimension(
                name="Data Freshness",
                score=freshness_score,
                max_score=15.0,
                explanation=f"{len(recent_items)}/{len(evidence)} items dated within 30 days.",
            ),
            ConfidenceDimension(
                name="Cross-Source Agreement",
                score=agreement_score,
                max_score=15.0,
                explanation=(
                    "Measures alignment across financial, news, technical, and peer signals."
                ),
            ),
            ConfidenceDimension(
                name="Calculation Consistency",
                score=calc_score,
                max_score=15.0,
                explanation=(
                    f"{calc_count} verified calculations, {num_conflicts} numerical conflicts."
                ),
            ),
            ConfidenceDimension(
                name="Contradiction Burden",
                score=contradiction_score,
                max_score=15.0,
                explanation=f"{len(contradictions)} contradiction(s) evaluated.",
            ),
        ]

        total = round(min(100.0, max(0.0, sum(d.score for d in dimensions))), 1)
        unresolved_count = sum(1 for c in contradictions if c.status == "unresolved")
        total_findings_count = (
            (evidence_summary.findings_linked_count + evidence_summary.ungrounded_findings_count)
            if evidence_summary
            else len(all_findings)
        )
        coverage_pct = (
            round((evidence_summary.findings_linked_count / total_findings_count) * 100.0, 1)
            if (evidence_summary and total_findings_count > 0)
            else None
        )
        return ConfidenceBreakdown(
            total_score=total,
            dimensions=dimensions,
            strong_points=strong_points,
            weak_points=weak_points,
            evidence_coverage_pct=coverage_pct,
            contradiction_count=len(contradictions),
            unresolved_contradiction_count=unresolved_count,
        )
