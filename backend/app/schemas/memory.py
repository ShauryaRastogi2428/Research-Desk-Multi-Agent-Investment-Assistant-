from datetime import datetime

from pydantic import BaseModel, Field


class MetricDelta(BaseModel):
    """Change in a tracked financial or market metric between two research runs."""

    metric_name: str
    previous_value: float | None = None
    current_value: float | None = None
    delta: float | None = None
    delta_pct: float | None = None
    material: bool = False
    unit: str | None = None


class ResearchRunSummary(BaseModel):
    """Compact summary of a persisted research run for history listings."""

    research_run_id: str
    ticker: str | None = None
    company_name: str = ""
    user_query: str
    status: str
    confidence_score: float | None = None
    stronger_side: str | None = None
    created_at: datetime
    completed_at: datetime | None = None


class ResearchChangeReport(BaseModel):
    """Comparison answering 'What changed since last research?'."""

    current_run_id: str
    previous_run_id: str | None = None
    ticker: str
    has_previous_run: bool
    summary: str
    metric_deltas: list[MetricDelta] = Field(default_factory=list)
    previous_confidence_score: float | None = None
    current_confidence_score: float | None = None
    confidence_delta: float | None = None
    verdict_shifted: bool = False
    previous_verdict_side: str | None = None
    current_verdict_side: str | None = None
    previous_evidence_count: int | None = None
    current_evidence_count: int | None = None
    previous_thesis_statement: str | None = None
    current_thesis_statement: str | None = None
    previous_run_at: datetime | None = None
    current_run_at: datetime | None = None
    new_risks: list[str] = Field(default_factory=list)
    resolved_or_dropped_risks: list[str] = Field(default_factory=list)
    new_catalysts: list[str] = Field(default_factory=list)
    new_contradictions: list[str] = Field(default_factory=list)
    new_evidence_claims: list[str] = Field(default_factory=list)
