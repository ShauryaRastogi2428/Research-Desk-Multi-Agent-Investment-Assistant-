from datetime import UTC, datetime

from pydantic import BaseModel

from app.schemas.agents import AgentFinding
from app.schemas.data_layer import CompanyDataSnapshot
from app.schemas.evidence import EvidenceItem, EvidenceSummary, EvidenceType


class EvidenceNormalizationResult(BaseModel):
    """Output produced by EvidenceAgent."""

    evidence: list[EvidenceItem]
    summary: EvidenceSummary
    financial_findings: list[AgentFinding]
    news_findings: list[AgentFinding]
    technical_findings: list[AgentFinding]
    competitor_findings: list[AgentFinding]
    earnings_findings: list[AgentFinding] = []


_AGENT_PREFIX_AND_TYPE: dict[str, tuple[str, EvidenceType, float]] = {
    "FinancialAgent": ("FIN", "financial_data", 0.90),
    "TechnicalAgent": ("TECH", "market_data", 0.90),
    "NewsAgent": ("NEWS", "news", 0.72),
    "CompetitorAgent": ("PEER", "peer_data", 0.82),
    "EarningsAgent": ("EARN", "company_announcement", 0.88),
}


class EvidenceAgent:
    """Normalizes agent findings and primary sources into traceable EvidenceItems."""

    AGENT_NAME = "EvidenceAgent"

    def normalize(
        self,
        snapshot: CompanyDataSnapshot | None,
        financial_findings: list[AgentFinding],
        news_findings: list[AgentFinding],
        technical_findings: list[AgentFinding],
        competitor_findings: list[AgentFinding],
        earnings_findings: list[AgentFinding] | None = None,
    ) -> EvidenceNormalizationResult:
        now = datetime.now(UTC)
        evidence_items: list[EvidenceItem] = []
        dedup_index: dict[tuple[str, str], EvidenceItem] = {}
        counters: dict[str, int] = {
            "FIL": 0,
            "FIN": 0,
            "TECH": 0,
            "NEWS": 0,
            "PEER": 0,
            "EARN": 0,
        }

        def _next_id(prefix: str) -> str:
            counters[prefix] = counters.get(prefix, 0) + 1
            return f"EV-{prefix}-{counters[prefix]:03d}"

        if snapshot is not None:
            for filing in snapshot.filings:
                claim = (
                    f"SEC {filing.form_type} filing (accession {filing.accession_number})"
                    + (f" filed on {filing.filing_date}" if filing.filing_date else "")
                )
                key = (claim.lower(), filing.document_url.lower())
                if key in dedup_index:
                    continue
                ev = EvidenceItem(
                    id=_next_id("FIL"),
                    source_name=filing.source_name,
                    source_url=filing.document_url,
                    source_date=None,
                    retrieved_at=filing.retrieved_at,
                    evidence_type="filing",
                    claim_type="FACT",
                    claim=claim,
                    excerpt=filing.description,
                    value=filing.form_type,
                    reliability=0.95,
                    agent_name=self.AGENT_NAME,
                )
                dedup_index[key] = ev
                evidence_items.append(ev)

        def _process_group(findings: list[AgentFinding]) -> list[AgentFinding]:
            updated: list[AgentFinding] = []
            supporting_ids: list[str] = []

            for finding in findings:
                if finding.claim_type in ("FACT", "CALCULATION"):
                    prefix, base_type, base_rel = _AGENT_PREFIX_AND_TYPE.get(
                        finding.agent_name, ("FIN", "financial_data", 0.8)
                    )
                    ev_type: EvidenceType = (
                        "calculated_metric" if finding.claim_type == "CALCULATION" else base_type
                    )
                    reliability = base_rel
                    if ev_type == "news" and finding.source_date is None:
                        reliability = max(0.55, base_rel - 0.12)

                    source_key = (finding.source_url or finding.source_name).strip().lower()
                    dedup_key = (finding.statement.strip().lower(), source_key)

                    if dedup_key in dedup_index:
                        ev = dedup_index[dedup_key]
                        if finding.id not in ev.linked_finding_ids:
                            ev.linked_finding_ids.append(finding.id)
                    else:
                        ev = EvidenceItem(
                            id=_next_id(prefix),
                            source_name=finding.source_name,
                            source_url=finding.source_url,
                            source_date=finding.source_date,
                            retrieved_at=now,
                            evidence_type=ev_type,
                            claim_type=finding.claim_type,
                            claim=finding.statement,
                            value=finding.metric_value,
                            unit=finding.unit,
                            reliability=round(reliability, 2),
                            agent_name=finding.agent_name,
                            linked_finding_ids=[finding.id],
                        )
                        dedup_index[dedup_key] = ev
                        evidence_items.append(ev)

                    supporting_ids.append(ev.id)
                    updated.append(finding.model_copy(update={"evidence_ids": [ev.id]}))
                else:
                    # INTERPRETATION / THESIS links to supporting FACT/CALCULATION evidence IDs
                    linked = list(dict.fromkeys(supporting_ids))
                    for ev_id in linked:
                        for ev in evidence_items:
                            if ev.id == ev_id and finding.id not in ev.linked_finding_ids:
                                ev.linked_finding_ids.append(finding.id)
                    updated.append(finding.model_copy(update={"evidence_ids": linked}))

            return updated

        norm_fin = _process_group(financial_findings)
        norm_news = _process_group(news_findings)
        norm_tech = _process_group(technical_findings)
        norm_comp = _process_group(competitor_findings)
        norm_earn = _process_group(earnings_findings or [])

        all_findings = norm_fin + norm_news + norm_tech + norm_comp + norm_earn
        linked_count = sum(1 for f in all_findings if f.evidence_ids)
        ungrounded_count = len(all_findings) - linked_count

        by_type: dict[str, int] = {}
        by_claim: dict[str, int] = {}
        for ev in evidence_items:
            by_type[ev.evidence_type] = by_type.get(ev.evidence_type, 0) + 1
            by_claim[ev.claim_type] = by_claim.get(ev.claim_type, 0) + 1

        avg_rel = (
            round(sum(ev.reliability for ev in evidence_items) / len(evidence_items), 3)
            if evidence_items
            else 0.0
        )

        summary = EvidenceSummary(
            total_items=len(evidence_items),
            by_evidence_type=by_type,
            by_claim_type=by_claim,
            average_reliability=avg_rel,
            findings_linked_count=linked_count,
            ungrounded_findings_count=ungrounded_count,
        )

        return EvidenceNormalizationResult(
            evidence=evidence_items,
            summary=summary,
            financial_findings=norm_fin,
            news_findings=norm_news,
            technical_findings=norm_tech,
            competitor_findings=norm_comp,
            earnings_findings=norm_earn,
        )
