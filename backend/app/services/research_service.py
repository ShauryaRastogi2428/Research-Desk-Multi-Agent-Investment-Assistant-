import asyncio
import logging
from datetime import UTC, datetime
from uuid import uuid4

from app.graph.orchestrator import ResearchOrchestrator
from app.schemas.memory import ResearchChangeReport, ResearchRunSummary
from app.schemas.research import (
    ResearchRequest,
    ResearchState,
    ResearchStatusResponse,
)
from app.services.memory_service import ResearchMemoryService

logger = logging.getLogger(__name__)


class ResearchService:
    """Manages execution, persistence, history, and retrieval of research runs."""

    def __init__(
        self,
        orchestrator: ResearchOrchestrator | None = None,
        memory: ResearchMemoryService | None = None,
    ) -> None:
        self.orchestrator = orchestrator or ResearchOrchestrator()
        self.memory = memory or ResearchMemoryService()
        self._tasks: dict[str, asyncio.Task[None]] = {}

    async def start_research(self, request: ResearchRequest) -> ResearchState:
        run_id = str(uuid4())
        if not request.async_mode:
            state = await self.orchestrator.run(
                user_query=request.query,
                ticker=request.ticker,
                period=request.period,
                run_id=run_id,
            )
            await self.memory.save_run(state)
            return state

        initial = ResearchState(
            research_run_id=run_id,
            user_query=request.query,
            ticker=request.ticker,
            period=request.period,
            status="running",
            created_at=datetime.now(UTC),
        )
        await self.memory.save_run(initial)

        async def _run_bg() -> None:
            try:
                final_state = await self.orchestrator.run(
                    user_query=request.query,
                    ticker=request.ticker,
                    period=request.period,
                    run_id=run_id,
                )
                await self.memory.save_run(final_state)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Background research run %s failed", run_id)
                failed_state = initial.model_copy(
                    update={
                        "status": "failed",
                        "errors": [str(exc)],
                        "completed_at": datetime.now(UTC),
                    }
                )
                await self.memory.save_run(failed_state)
            finally:
                self._tasks.pop(run_id, None)

        self._tasks[run_id] = asyncio.create_task(_run_bg())
        return initial

    async def get_run(self, run_id: str) -> ResearchState | None:
        return await self.memory.get_run(run_id)

    async def get_run_status(self, run_id: str) -> ResearchStatusResponse | None:
        state = await self.memory.get_run(run_id)
        if state is None:
            return None
        return ResearchStatusResponse(
            research_run_id=state.research_run_id,
            status=state.status,
            company_name=state.company_name,
            ticker=state.ticker,
            agent_statuses=state.agent_statuses,
            completeness=state.completeness,
            errors=state.errors,
            created_at=state.created_at,
            completed_at=state.completed_at,
        )

    async def get_run_changes(self, run_id: str) -> ResearchChangeReport | None:
        current = await self.memory.get_run(run_id)
        if current is None:
            return None
        previous = await self.memory.get_previous_run(current)
        return self.memory.compare_runs(current=current, previous=previous)

    async def get_company_history(
        self, ticker: str, limit: int = 20
    ) -> list[ResearchRunSummary]:
        return await self.memory.get_company_history(ticker=ticker, limit=limit)


_default_research_service: ResearchService | None = None


def get_research_service() -> ResearchService:
    """Return singleton ResearchService for FastAPI dependency injection."""
    global _default_research_service
    if _default_research_service is None:
        _default_research_service = ResearchService()
    return _default_research_service
