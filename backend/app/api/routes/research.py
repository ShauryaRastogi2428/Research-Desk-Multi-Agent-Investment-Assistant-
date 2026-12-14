from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.schemas.agents import EarningsAnalysisResult
from app.schemas.contradiction import Contradiction
from app.schemas.debate import DebateResult
from app.schemas.evidence import EvidenceItem, EvidenceSummary
from app.schemas.memory import ResearchChangeReport
from app.schemas.report import ResearchReport
from app.schemas.research import (
    ResearchRequest,
    ResearchState,
    ResearchStatusResponse,
)
from app.services.research_service import ResearchService, get_research_service

router = APIRouter(prefix="/api/research", tags=["research"])

ResearchServiceDep = Annotated[ResearchService, Depends(get_research_service)]


@router.post("", response_model=ResearchState)
async def create_research_run(
    payload: ResearchRequest,
    service: ResearchServiceDep,
) -> ResearchState:
    """Trigger a new multi-agent research run."""
    return await service.start_research(payload)


@router.get("/{run_id}", response_model=ResearchState)
async def get_research_run(
    run_id: str,
    service: ResearchServiceDep,
) -> ResearchState:
    """Retrieve full structured state and agent results for a research run."""
    run = await service.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Research run '{run_id}' not found.")
    return run


@router.get("/{run_id}/status", response_model=ResearchStatusResponse)
async def get_research_run_status(
    run_id: str,
    service: ResearchServiceDep,
) -> ResearchStatusResponse:
    """Retrieve per-agent task statuses and completeness for a research run."""
    status = await service.get_run_status(run_id)
    if status is None:
        raise HTTPException(status_code=404, detail=f"Research run '{run_id}' not found.")
    return status


@router.get("/{run_id}/evidence")
async def get_research_run_evidence(
    run_id: str,
    service: ResearchServiceDep,
) -> dict[str, list[EvidenceItem] | EvidenceSummary | None]:
    """Retrieve normalized evidence records and traceability summary for a research run."""
    run = await service.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Research run '{run_id}' not found.")
    return {
        "evidence": run.evidence,
        "summary": run.evidence_summary,
    }


@router.get("/{run_id}/contradictions", response_model=list[Contradiction])
async def get_research_run_contradictions(
    run_id: str,
    service: ResearchServiceDep,
) -> list[Contradiction]:
    """Retrieve detected contradictions and unresolved conflicts for a research run."""
    run = await service.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Research run '{run_id}' not found.")
    return run.contradictions


@router.get("/{run_id}/debate", response_model=DebateResult)
async def get_research_run_debate(
    run_id: str,
    service: ResearchServiceDep,
) -> DebateResult:
    """Retrieve Bull/Bear arguments and neutral Judge verdict for a research run."""
    run = await service.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Research run '{run_id}' not found.")
    return DebateResult(
        bull_arguments=run.bull_arguments,
        bear_arguments=run.bear_arguments,
        judge_verdict=run.judge_verdict,
    )


@router.get("/{run_id}/report", response_model=ResearchReport)
async def get_research_run_report(
    run_id: str,
    service: ResearchServiceDep,
) -> ResearchReport:
    """Retrieve final research thesis, risks, catalysts, and confidence breakdown."""
    run = await service.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Research run '{run_id}' not found.")
    return ResearchReport(
        research_run_id=run.research_run_id,
        company_name=run.company_name,
        ticker=run.ticker,
        generated_at=run.completed_at or run.created_at,
        risks=run.risks,
        catalysts=run.catalysts,
        thesis=run.thesis,
        confidence=run.confidence,
        judge_verdict=run.judge_verdict,
        contradictions=run.contradictions,
    )


@router.get("/{run_id}/earnings", response_model=EarningsAnalysisResult | None)
async def get_research_run_earnings(
    run_id: str,
    service: ResearchServiceDep,
) -> EarningsAnalysisResult | None:
    """Retrieve earnings intelligence output for a research run."""
    run = await service.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Research run '{run_id}' not found.")
    return run.earnings_result


@router.get("/{run_id}/changes", response_model=ResearchChangeReport)
async def get_research_run_changes(
    run_id: str,
    service: ResearchServiceDep,
) -> ResearchChangeReport:
    """Compare this research run against the previous run for the same company."""
    report = await service.get_run_changes(run_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"Research run '{run_id}' not found.")
    return report
