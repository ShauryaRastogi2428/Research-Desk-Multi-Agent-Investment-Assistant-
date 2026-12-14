import logging

from sqlalchemy import desc, select

from app.db.session import get_session_factory
from app.models.entities import Company, Evidence, ResearchRun
from app.schemas.memory import MetricDelta, ResearchChangeReport, ResearchRunSummary
from app.schemas.research import ResearchState

logger = logging.getLogger(__name__)


class ResearchMemoryService:
    """Persists completed research runs and computes run-over-run change reports."""

    def __init__(self, use_db: bool = True) -> None:
        self._use_db = use_db
        self._runs_by_id: dict[str, ResearchState] = {}
        self._run_ids_by_ticker: dict[str, list[str]] = {}

    async def save_run(self, state: ResearchState) -> None:
        """Persist run in memory and best-effort to PostgreSQL when reachable."""
        self._runs_by_id[state.research_run_id] = state
        if state.ticker:
            tk = state.ticker.upper()
            bucket = self._run_ids_by_ticker.setdefault(tk, [])
            if state.research_run_id not in bucket:
                bucket.append(state.research_run_id)

        if not self._use_db or not state.ticker:
            return

        try:
            session_factory = get_session_factory()
            async with session_factory() as session:
                stmt = select(Company).where(Company.ticker == state.ticker.upper())
                company = (await session.execute(stmt)).scalar_one_or_none()
                if company is None:
                    profile = state.snapshot.profile if state.snapshot else None
                    company = Company(
                        ticker=state.ticker.upper(),
                        name=state.company_name or state.ticker.upper(),
                        exchange=profile.exchange if profile else None,
                        sector=profile.sector if profile else None,
                        industry=profile.industry if profile else None,
                        currency=profile.currency if profile else None,
                        country=profile.country if profile else None,
                        market_cap=profile.market_cap if profile else None,
                    )
                    session.add(company)
                    await session.flush()

                run_row = await session.get(ResearchRun, state.research_run_id)
                conf_score = state.confidence.total_score if state.confidence else None
                serialized = state.model_dump_json()
                if run_row is None:
                    run_row = ResearchRun(
                        id=state.research_run_id,
                        company_id=company.id,
                        ticker=state.ticker.upper(),
                        user_query=state.user_query,
                        status=state.status,
                        confidence_score=conf_score,
                        state_json=serialized,
                        created_at=state.created_at,
                        completed_at=state.completed_at,
                    )
                    session.add(run_row)
                else:
                    run_row.status = state.status
                    run_row.confidence_score = conf_score
                    run_row.state_json = serialized
                    run_row.completed_at = state.completed_at

                await session.flush()

                for ev in state.evidence:
                    ev_row = Evidence(
                        company_id=company.id,
                        research_run_id=state.research_run_id,
                        source_name=ev.source_name,
                        source_url=ev.source_url,
                        source_date=ev.source_date,
                        retrieved_at=ev.retrieved_at,
                        evidence_type=ev.evidence_type,
                        claim=ev.claim,
                        excerpt=ev.excerpt,
                        value_text=str(ev.value) if ev.value is not None else None,
                        value_numeric=float(ev.value)
                        if isinstance(ev.value, (int, float))
                        else None,
                        unit=ev.unit,
                        reliability=ev.reliability,
                    )
                    session.add(ev_row)

                await session.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "PostgreSQL persistence skipped/unavailable for run %s: %s",
                state.research_run_id,
                exc,
            )

    async def get_run(self, run_id: str) -> ResearchState | None:
        if run_id in self._runs_by_id:
            return self._runs_by_id[run_id]

        if not self._use_db:
            return None

        try:
            session_factory = get_session_factory()
            async with session_factory() as session:
                row = await session.get(ResearchRun, run_id)
                if row and row.state_json:
                    state = ResearchState.model_validate_json(row.state_json)
                    self._runs_by_id[run_id] = state
                    return state
        except Exception as exc:  # noqa: BLE001
            logger.warning("PostgreSQL run lookup skipped for %s: %s", run_id, exc)
        return None

    async def get_company_history(
        self, ticker: str, limit: int = 20
    ) -> list[ResearchRunSummary]:
        tk = ticker.strip().upper()
        summaries_by_id: dict[str, ResearchRunSummary] = {}

        if self._use_db:
            try:
                session_factory = get_session_factory()
                async with session_factory() as session:
                    stmt = (
                        select(ResearchRun)
                        .where(ResearchRun.ticker == tk)
                        .order_by(desc(ResearchRun.created_at))
                        .limit(limit)
                    )
                    rows = (await session.execute(stmt)).scalars().all()
                    for row in rows:
                        if row.state_json:
                            st = ResearchState.model_validate_json(row.state_json)
                            summaries_by_id[row.id] = self._to_summary(st)
            except Exception as exc:  # noqa: BLE001
                logger.warning("PostgreSQL history lookup skipped for %s: %s", tk, exc)

        for run_id in self._run_ids_by_ticker.get(tk, []):
            st = self._runs_by_id.get(run_id)
            if st is not None:
                summaries_by_id[run_id] = self._to_summary(st)

        ordered = sorted(summaries_by_id.values(), key=lambda s: s.created_at, reverse=True)
        return ordered[:limit]

    async def get_previous_run(self, current: ResearchState) -> ResearchState | None:
        if not current.ticker:
            return None
        history = await self.get_company_history(current.ticker, limit=20)
        for item in history:
            if (
                item.research_run_id != current.research_run_id
                and item.created_at <= current.created_at
            ):
                return await self.get_run(item.research_run_id)
        return None

    def compare_runs(
        self, current: ResearchState, previous: ResearchState | None
    ) -> ResearchChangeReport:
        ticker = current.ticker or ""
        if previous is None:
            return ResearchChangeReport(
                current_run_id=current.research_run_id,
                previous_run_id=None,
                ticker=ticker,
                has_previous_run=False,
                summary=(
                    f"No prior research run found for {ticker}; "
                    "this run establishes the baseline."
                ),
            )

        metric_deltas: list[MetricDelta] = []
        curr_mkt = current.snapshot.market_data if current.snapshot else None
        prev_mkt = previous.snapshot.market_data if previous.snapshot else None
        curr_fin = curr_mkt.financials if curr_mkt else None
        prev_fin = prev_mkt.financials if prev_mkt else None

        def _add_delta(
            name: str, prev_val: float | None, curr_val: float | None, unit: str | None = None
        ) -> None:
            if prev_val is None or curr_val is None:
                return
            delta = round(curr_val - prev_val, 4)
            delta_pct = (
                round(((curr_val - prev_val) / abs(prev_val)) * 100.0, 2)
                if prev_val != 0
                else None
            )
            material = (delta_pct is not None and abs(delta_pct) >= 5.0) or (
                name == "confidence_score" and abs(delta) >= 5.0
            )
            metric_deltas.append(
                MetricDelta(
                    metric_name=name,
                    previous_value=prev_val,
                    current_value=curr_val,
                    delta=delta,
                    delta_pct=delta_pct,
                    material=material,
                    unit=unit,
                )
            )

        _add_delta(
            "current_price",
            prev_mkt.current_price if prev_mkt else None,
            curr_mkt.current_price if curr_mkt else None,
            curr_mkt.currency if curr_mkt else None,
        )
        _add_delta(
            "revenue",
            prev_fin.revenue if prev_fin else None,
            curr_fin.revenue if curr_fin else None,
            curr_fin.currency if curr_fin else None,
        )
        _add_delta(
            "operating_margin",
            prev_fin.operating_margin if prev_fin else None,
            curr_fin.operating_margin if curr_fin else None,
            "ratio",
        )
        _add_delta(
            "pe_trailing",
            prev_fin.pe_trailing if prev_fin else None,
            curr_fin.pe_trailing if curr_fin else None,
            "x",
        )

        prev_conf = previous.confidence.total_score if previous.confidence else None
        curr_conf = current.confidence.total_score if current.confidence else None
        conf_delta = (
            round(curr_conf - prev_conf, 1)
            if (prev_conf is not None and curr_conf is not None)
            else None
        )
        if prev_conf is not None and curr_conf is not None:
            _add_delta("confidence_score", prev_conf, curr_conf, "pts")

        prev_side = previous.judge_verdict.stronger_side if previous.judge_verdict else None
        curr_side = current.judge_verdict.stronger_side if current.judge_verdict else None
        verdict_shifted = (
            prev_side is not None and curr_side is not None and prev_side != curr_side
        )

        prev_risks = {r.title for r in previous.risks}
        curr_risks = {r.title for r in current.risks}
        new_risks = sorted(curr_risks - prev_risks)
        dropped_risks = sorted(prev_risks - curr_risks)

        prev_cats = {c.title for c in previous.catalysts}
        curr_cats = {c.title for c in current.catalysts}
        new_catalysts = sorted(curr_cats - prev_cats)

        prev_contras = {c.title for c in previous.contradictions}
        curr_contras = {c.title for c in current.contradictions}
        new_contradictions = sorted(curr_contras - prev_contras)

        prev_claims = {ev.claim for ev in previous.evidence}
        new_evidence_claims = [
            ev.claim for ev in current.evidence if ev.claim not in prev_claims
        ][:8]

        material_count = sum(1 for d in metric_deltas if d.material)
        summary = (
            f"Compared against prior run {previous.research_run_id[:8]}: "
            f"{material_count} material metric change(s), "
            f"{len(new_risks)} new risk(s), {len(new_catalysts)} new catalyst(s), "
            f"{len(new_contradictions)} new contradiction(s)"
            + (f", verdict shifted ({prev_side} -> {curr_side})." if verdict_shifted else ".")
        )

        prev_thesis = previous.thesis.thesis_statement if previous.thesis else None
        curr_thesis = current.thesis.thesis_statement if current.thesis else None

        return ResearchChangeReport(
            current_run_id=current.research_run_id,
            previous_run_id=previous.research_run_id,
            ticker=ticker,
            has_previous_run=True,
            summary=summary,
            metric_deltas=metric_deltas,
            previous_confidence_score=prev_conf,
            current_confidence_score=curr_conf,
            confidence_delta=conf_delta,
            verdict_shifted=verdict_shifted,
            previous_verdict_side=prev_side,
            current_verdict_side=curr_side,
            previous_evidence_count=len(previous.evidence),
            current_evidence_count=len(current.evidence),
            previous_thesis_statement=prev_thesis,
            current_thesis_statement=curr_thesis,
            previous_run_at=previous.completed_at or previous.created_at,
            current_run_at=current.completed_at or current.created_at,
            new_risks=new_risks,
            resolved_or_dropped_risks=dropped_risks,
            new_catalysts=new_catalysts,
            new_contradictions=new_contradictions,
            new_evidence_claims=new_evidence_claims,
        )

    @staticmethod
    def _to_summary(state: ResearchState) -> ResearchRunSummary:
        return ResearchRunSummary(
            research_run_id=state.research_run_id,
            ticker=state.ticker,
            company_name=state.company_name,
            user_query=state.user_query,
            status=state.status,
            confidence_score=state.confidence.total_score if state.confidence else None,
            stronger_side=state.judge_verdict.stronger_side if state.judge_verdict else None,
            created_at=state.created_at,
            completed_at=state.completed_at,
        )
