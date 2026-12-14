import re
from datetime import UTC, datetime
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from app.agents.bear import BearAgent
from app.agents.bull import BullAgent
from app.agents.competitor import CompetitorAgent
from app.agents.confidence import ConfidenceScorer
from app.agents.contradiction import ContradictionAgent
from app.agents.earnings import EarningsIntelligenceAgent
from app.agents.evidence import EvidenceAgent
from app.agents.financial import FinancialAgent
from app.agents.judge import JudgeAgent
from app.agents.news import NewsAgent
from app.agents.risk import RiskAgent
from app.agents.technical import TechnicalAgent
from app.agents.thesis import ThesisAgent
from app.graph.state import GraphState, graph_state_to_research_state
from app.schemas.research import (
    AgentTaskKey,
    AgentTaskStatus,
    CompletenessReport,
    ResearchPlan,
    ResearchState,
)
from app.services.data_layer import (
    CompanyNotFoundError,
    DataLayerService,
    compute_snapshot_freshness,
)

_TASK_TO_NODE: dict[AgentTaskKey, str] = {
    "financial": "financial_node",
    "news": "news_node",
    "technical": "technical_node",
    "competitor": "competitor_node",
    "earnings": "earnings_node",
}


def extract_target_query(user_query: str, explicit_ticker: str | None = None) -> str:
    """Extract a clean company name or ticker from a natural-language research prompt."""
    if explicit_ticker and explicit_ticker.strip():
        return explicit_ticker.strip()

    cleaned = user_query.strip()
    if " " not in cleaned and len(cleaned) <= 16:
        return cleaned

    # Strip common leading verbs and trailing clauses ("for a long-term view...", "identify...")
    stripped = re.sub(
        r"^(please\s+)?(analyse|analyze|research|investigate|evaluate|check|review)\s+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    stripped = re.split(
        r"\s+(?:for\s+a|for\s+an|for\s+the|with\s+respect|on\s+a|to\s+see)\b|[.?!,]",
        stripped,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    candidate = stripped.strip()
    return candidate if candidate else cleaned


def detect_research_horizon(user_query: str) -> str:
    lower = user_query.lower()
    if "long-term" in lower or "long term" in lower:
        return "long_term"
    if "medium-term" in lower or "medium term" in lower:
        return "medium_term"
    if "short-term" in lower or "short term" in lower:
        return "short_term"
    return "unspecified"


class ResearchOrchestrator:
    """LangGraph-powered orchestrator coordinating parallel specialist agents."""

    def __init__(
        self,
        data_layer: DataLayerService | None = None,
        financial_agent: FinancialAgent | None = None,
        news_agent: NewsAgent | None = None,
        technical_agent: TechnicalAgent | None = None,
        competitor_agent: CompetitorAgent | None = None,
        earnings_agent: EarningsIntelligenceAgent | None = None,
        evidence_agent: EvidenceAgent | None = None,
        contradiction_agent: ContradictionAgent | None = None,
        bull_agent: BullAgent | None = None,
        bear_agent: BearAgent | None = None,
        judge_agent: JudgeAgent | None = None,
        risk_agent: RiskAgent | None = None,
        thesis_agent: ThesisAgent | None = None,
        confidence_scorer: ConfidenceScorer | None = None,
    ) -> None:
        self.data_layer = data_layer or DataLayerService()
        self.financial_agent = financial_agent or FinancialAgent()
        self.news_agent = news_agent or NewsAgent()
        self.technical_agent = technical_agent or TechnicalAgent()
        self.competitor_agent = competitor_agent or CompetitorAgent()
        self.earnings_agent = earnings_agent or EarningsIntelligenceAgent()
        self.evidence_agent = evidence_agent or EvidenceAgent()
        self.contradiction_agent = contradiction_agent or ContradictionAgent()
        self.bull_agent = bull_agent or BullAgent()
        self.bear_agent = bear_agent or BearAgent()
        self.judge_agent = judge_agent or JudgeAgent()
        self.risk_agent = risk_agent or RiskAgent()
        self.thesis_agent = thesis_agent or ThesisAgent()
        self.confidence_scorer = confidence_scorer or ConfidenceScorer()
        self._graph = self._build_graph()

    def _build_graph(self):  # type: ignore[no-untyped-def]
        builder = StateGraph(GraphState)

        builder.add_node("plan_and_fetch", self._plan_and_fetch_node)
        builder.add_node("financial_node", self._financial_node)
        builder.add_node("news_node", self._news_node)
        builder.add_node("technical_node", self._technical_node)
        builder.add_node("competitor_node", self._competitor_node)
        builder.add_node("earnings_node", self._earnings_node)
        builder.add_node("evidence_node", self._evidence_node)
        builder.add_node("contradiction_node", self._contradiction_node)
        builder.add_node("bull_node", self._bull_node)
        builder.add_node("bear_node", self._bear_node)
        builder.add_node("judge_node", self._judge_node)
        builder.add_node("risk_node", self._risk_node)
        builder.add_node("thesis_node", self._thesis_node)
        builder.add_node("validate_completeness", self._validate_completeness_node)
        builder.add_node("confidence_node", self._confidence_node)

        builder.add_edge(START, "plan_and_fetch")
        builder.add_conditional_edges(
            "plan_and_fetch",
            self._route_after_plan,
            [
                "financial_node",
                "news_node",
                "technical_node",
                "competitor_node",
                "earnings_node",
                "validate_completeness",
            ],
        )

        for node_name in _TASK_TO_NODE.values():
            builder.add_edge(node_name, "evidence_node")

        builder.add_edge("evidence_node", "contradiction_node")
        builder.add_edge("contradiction_node", "bull_node")
        builder.add_edge("contradiction_node", "bear_node")
        builder.add_edge("bull_node", "judge_node")
        builder.add_edge("bear_node", "judge_node")
        builder.add_edge("judge_node", "risk_node")
        builder.add_edge("risk_node", "thesis_node")
        builder.add_edge("thesis_node", "validate_completeness")
        builder.add_edge("validate_completeness", "confidence_node")
        builder.add_edge("confidence_node", END)
        return builder.compile()

    @staticmethod
    def _route_after_plan(state: GraphState) -> list[str] | str:
        if state.get("snapshot") is None:
            return "validate_completeness"
        plan = state.get("plan")
        tasks: list[AgentTaskKey] = (
            plan.tasks
            if plan is not None
            else ["financial", "news", "technical", "competitor", "earnings"]
        )
        nodes = [_TASK_TO_NODE[t] for t in tasks if t in _TASK_TO_NODE]
        return nodes or "validate_completeness"

    async def _plan_and_fetch_node(self, state: GraphState) -> dict:
        user_query = state["user_query"]
        explicit_ticker = state.get("ticker")
        period = state.get("period", "6mo")

        target = extract_target_query(user_query, explicit_ticker)
        horizon = detect_research_horizon(user_query)
        tasks: list[AgentTaskKey] = ["financial", "news", "technical", "competitor", "earnings"]
        focus_areas = [
            "financial_health",
            "recent_catalysts_and_news",
            "price_trend_and_volatility",
            "peer_benchmarking",
            "earnings_calendar_and_estimates",
        ]

        initial_statuses = {
            t: AgentTaskStatus(agent_name=t, status="pending") for t in tasks
        }

        try:
            snapshot = await self.data_layer.get_company_snapshot(target, period=period)
            plan = ResearchPlan(
                target_query=target,
                resolved_ticker=snapshot.profile.ticker,
                research_horizon=horizon,  # type: ignore[arg-type]
                tasks=tasks,
                focus_areas=focus_areas,
            )
            freshness = (
                list(snapshot.freshness)
                if snapshot.freshness
                else compute_snapshot_freshness(
                    market_data=snapshot.market_data,
                    news=snapshot.news,
                    filings=snapshot.filings,
                    earnings_calendar=snapshot.earnings_calendar,
                    reference_now=datetime.now(UTC),
                )
            )
            return {
                "status": "running",
                "company_name": snapshot.profile.name,
                "ticker": snapshot.profile.ticker,
                "plan": plan,
                "snapshot": snapshot,
                "data_freshness": freshness,
                "agent_statuses": initial_statuses,
            }
        except CompanyNotFoundError as exc:
            plan = ResearchPlan(
                target_query=target,
                resolved_ticker=explicit_ticker,
                research_horizon=horizon,  # type: ignore[arg-type]
                tasks=tasks,
                focus_areas=focus_areas,
            )
            return {
                "status": "failed",
                "plan": plan,
                "snapshot": None,
                "agent_statuses": initial_statuses,
                "errors": [str(exc)],
            }
        except Exception as exc:  # noqa: BLE001
            plan = ResearchPlan(
                target_query=target,
                resolved_ticker=explicit_ticker,
                research_horizon=horizon,  # type: ignore[arg-type]
                tasks=tasks,
                focus_areas=focus_areas,
            )
            return {
                "status": "failed",
                "plan": plan,
                "snapshot": None,
                "agent_statuses": initial_statuses,
                "errors": [f"Data retrieval failed: {exc}"],
            }

    async def _financial_node(self, state: GraphState) -> dict:
        started = datetime.now(UTC)
        snapshot = state["snapshot"]
        assert snapshot is not None
        try:
            res = await self.financial_agent.analyze(snapshot.profile, snapshot.market_data)
            return {
                "financial_result": res,
                "financial_findings": res.findings,
                "agent_statuses": {
                    "financial": AgentTaskStatus(
                        agent_name="financial",
                        status="completed",
                        started_at=started,
                        completed_at=datetime.now(UTC),
                        findings_count=len(res.findings),
                    )
                },
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "errors": [f"FinancialAgent failed: {exc}"],
                "agent_statuses": {
                    "financial": AgentTaskStatus(
                        agent_name="financial",
                        status="failed",
                        started_at=started,
                        completed_at=datetime.now(UTC),
                        error=str(exc),
                    )
                },
            }

    async def _news_node(self, state: GraphState) -> dict:
        started = datetime.now(UTC)
        snapshot = state["snapshot"]
        assert snapshot is not None
        try:
            res = await self.news_agent.analyze(
                snapshot.profile.ticker, snapshot.profile.name, snapshot.news
            )
            return {
                "news_result": res,
                "news_findings": res.findings,
                "agent_statuses": {
                    "news": AgentTaskStatus(
                        agent_name="news",
                        status="completed",
                        started_at=started,
                        completed_at=datetime.now(UTC),
                        findings_count=len(res.findings),
                    )
                },
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "errors": [f"NewsAgent failed: {exc}"],
                "agent_statuses": {
                    "news": AgentTaskStatus(
                        agent_name="news",
                        status="failed",
                        started_at=started,
                        completed_at=datetime.now(UTC),
                        error=str(exc),
                    )
                },
            }

    async def _technical_node(self, state: GraphState) -> dict:
        started = datetime.now(UTC)
        snapshot = state["snapshot"]
        assert snapshot is not None
        try:
            res = await self.technical_agent.analyze(snapshot.market_data)
            return {
                "technical_result": res,
                "technical_findings": res.findings,
                "agent_statuses": {
                    "technical": AgentTaskStatus(
                        agent_name="technical",
                        status="completed",
                        started_at=started,
                        completed_at=datetime.now(UTC),
                        findings_count=len(res.findings),
                    )
                },
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "errors": [f"TechnicalAgent failed: {exc}"],
                "agent_statuses": {
                    "technical": AgentTaskStatus(
                        agent_name="technical",
                        status="failed",
                        started_at=started,
                        completed_at=datetime.now(UTC),
                        error=str(exc),
                    )
                },
            }

    async def _competitor_node(self, state: GraphState) -> dict:
        started = datetime.now(UTC)
        snapshot = state["snapshot"]
        assert snapshot is not None
        try:
            res = await self.competitor_agent.analyze(snapshot.profile, snapshot.market_data)
            return {
                "competitor_result": res,
                "competitor_findings": res.findings,
                "agent_statuses": {
                    "competitor": AgentTaskStatus(
                        agent_name="competitor",
                        status="completed",
                        started_at=started,
                        completed_at=datetime.now(UTC),
                        findings_count=len(res.findings),
                    )
                },
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "errors": [f"CompetitorAgent failed: {exc}"],
                "agent_statuses": {
                    "competitor": AgentTaskStatus(
                        agent_name="competitor",
                        status="failed",
                        started_at=started,
                        completed_at=datetime.now(UTC),
                        error=str(exc),
                    )
                },
            }

    async def _earnings_node(self, state: GraphState) -> dict:
        started = datetime.now(UTC)
        snapshot = state["snapshot"]
        assert snapshot is not None
        try:
            res = await self.earnings_agent.analyze(snapshot.profile, snapshot)
            return {
                "earnings_result": res,
                "earnings_findings": res.findings,
                "agent_statuses": {
                    "earnings": AgentTaskStatus(
                        agent_name="earnings",
                        status="completed",
                        started_at=started,
                        completed_at=datetime.now(UTC),
                        findings_count=len(res.findings),
                    )
                },
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "errors": [f"EarningsAgent failed: {exc}"],
                "agent_statuses": {
                    "earnings": AgentTaskStatus(
                        agent_name="earnings",
                        status="failed",
                        started_at=started,
                        completed_at=datetime.now(UTC),
                        error=str(exc),
                    )
                },
            }

    async def _evidence_node(self, state: GraphState) -> dict:
        norm = self.evidence_agent.normalize(
            snapshot=state.get("snapshot"),
            financial_findings=state.get("financial_findings", []),
            news_findings=state.get("news_findings", []),
            technical_findings=state.get("technical_findings", []),
            competitor_findings=state.get("competitor_findings", []),
            earnings_findings=state.get("earnings_findings", []),
        )
        return {
            "evidence": norm.evidence,
            "evidence_summary": norm.summary,
            "financial_findings": norm.financial_findings,
            "news_findings": norm.news_findings,
            "technical_findings": norm.technical_findings,
            "competitor_findings": norm.competitor_findings,
            "earnings_findings": norm.earnings_findings,
        }

    async def _contradiction_node(self, state: GraphState) -> dict:
        all_findings = (
            list(state.get("financial_findings", []))
            + list(state.get("news_findings", []))
            + list(state.get("technical_findings", []))
            + list(state.get("competitor_findings", []))
            + list(state.get("earnings_findings", []))
        )
        conflicts = await self.contradiction_agent.detect(
            financial_result=state.get("financial_result"),
            news_result=state.get("news_result"),
            technical_result=state.get("technical_result"),
            competitor_result=state.get("competitor_result"),
            evidence=state.get("evidence", []),
            all_findings=all_findings,
        )
        return {"contradictions": conflicts}

    async def _bull_node(self, state: GraphState) -> dict:
        bull_args = await self.bull_agent.build_case(
            company_name=state.get("company_name", ""),
            ticker=state.get("ticker") or "",
            financial_result=state.get("financial_result"),
            news_result=state.get("news_result"),
            technical_result=state.get("technical_result"),
            competitor_result=state.get("competitor_result"),
            evidence=state.get("evidence", []),
        )
        return {"bull_arguments": bull_args}

    async def _bear_node(self, state: GraphState) -> dict:
        bear_args = await self.bear_agent.build_case(
            company_name=state.get("company_name", ""),
            ticker=state.get("ticker") or "",
            financial_result=state.get("financial_result"),
            news_result=state.get("news_result"),
            technical_result=state.get("technical_result"),
            competitor_result=state.get("competitor_result"),
            contradictions=state.get("contradictions", []),
            evidence=state.get("evidence", []),
        )
        return {"bear_arguments": bear_args}

    async def _judge_node(self, state: GraphState) -> dict:
        verdict = await self.judge_agent.adjudicate(
            company_name=state.get("company_name", ""),
            ticker=state.get("ticker") or "",
            bull_arguments=state.get("bull_arguments", []),
            bear_arguments=state.get("bear_arguments", []),
            contradictions=state.get("contradictions", []),
            evidence=state.get("evidence", []),
        )
        return {"judge_verdict": verdict}

    async def _risk_node(self, state: GraphState) -> dict:
        risks, catalysts = self.risk_agent.analyze(
            company_name=state.get("company_name", ""),
            ticker=state.get("ticker") or "",
            financial_result=state.get("financial_result"),
            news_result=state.get("news_result"),
            technical_result=state.get("technical_result"),
            competitor_result=state.get("competitor_result"),
            contradictions=state.get("contradictions", []),
            evidence=state.get("evidence", []),
        )
        return {"risks": risks, "catalysts": catalysts}

    async def _thesis_node(self, state: GraphState) -> dict:
        all_findings = (
            list(state.get("financial_findings", []))
            + list(state.get("news_findings", []))
            + list(state.get("technical_findings", []))
            + list(state.get("competitor_findings", []))
            + list(state.get("earnings_findings", []))
        )
        plan = state.get("plan")
        horizon = plan.research_horizon if plan else "unspecified"
        thesis = await self.thesis_agent.synthesize(
            company_name=state.get("company_name", ""),
            ticker=state.get("ticker") or "",
            research_horizon=horizon,
            financial_result=state.get("financial_result"),
            news_result=state.get("news_result"),
            technical_result=state.get("technical_result"),
            competitor_result=state.get("competitor_result"),
            evidence=state.get("evidence", []),
            all_findings=all_findings,
            contradictions=state.get("contradictions", []),
            bull_arguments=state.get("bull_arguments", []),
            bear_arguments=state.get("bear_arguments", []),
            judge_verdict=state.get("judge_verdict"),
            risks=state.get("risks", []),
            catalysts=state.get("catalysts", []),
        )
        return {"thesis": thesis}

    async def _confidence_node(self, state: GraphState) -> dict:
        if state.get("snapshot") is None:
            return {"confidence": None}
        all_findings = (
            list(state.get("financial_findings", []))
            + list(state.get("news_findings", []))
            + list(state.get("technical_findings", []))
            + list(state.get("competitor_findings", []))
            + list(state.get("earnings_findings", []))
        )
        confidence = self.confidence_scorer.score(
            completeness=state.get("completeness"),
            evidence=state.get("evidence", []),
            evidence_summary=state.get("evidence_summary"),
            all_findings=all_findings,
            financial_result=state.get("financial_result"),
            news_result=state.get("news_result"),
            technical_result=state.get("technical_result"),
            competitor_result=state.get("competitor_result"),
            contradictions=state.get("contradictions", []),
        )
        return {"confidence": confidence}

    @staticmethod
    async def _validate_completeness_node(state: GraphState) -> dict:
        statuses = state.get("agent_statuses", {})
        plan = state.get("plan")
        planned_tasks = list(plan.tasks) if plan else list(statuses.keys())
        snapshot = state.get("snapshot")

        completed_agents = [
            name
            for name in planned_tasks
            if statuses.get(name) and statuses[name].status == "completed"
        ]
        failed_agents = [
            name
            for name in planned_tasks
            if statuses.get(name) and statuses[name].status == "failed"
        ]
        missing_sections = [
            name for name in planned_tasks if name not in completed_agents
        ]

        ratio = (len(completed_agents) / len(planned_tasks)) if planned_tasks else 0.0
        is_complete = snapshot is not None and len(completed_agents) == len(planned_tasks)

        if snapshot is None or (planned_tasks and not completed_agents):
            final_status = "failed"
        elif is_complete:
            final_status = "completed"
        else:
            final_status = "partial"

        return {
            "status": final_status,
            "completeness": CompletenessReport(
                is_complete=is_complete,
                completed_agents=completed_agents,
                failed_agents=failed_agents,
                missing_sections=missing_sections,
                completeness_ratio=round(ratio, 3),
            ),
            "completed_at": datetime.now(UTC),
        }

    async def run(
        self,
        user_query: str,
        ticker: str | None = None,
        period: str = "6mo",
        run_id: str | None = None,
    ) -> ResearchState:
        """Execute the full LangGraph research workflow and return validated ResearchState."""
        initial_state: GraphState = {
            "research_run_id": run_id or str(uuid4()),
            "user_query": user_query,
            "company_name": "",
            "ticker": ticker,
            "period": period,
            "status": "running",
            "financial_findings": [],
            "news_findings": [],
            "technical_findings": [],
            "competitor_findings": [],
            "earnings_findings": [],
            "data_freshness": [],
            "evidence": [],
            "evidence_summary": None,
            "contradictions": [],
            "bull_arguments": [],
            "bear_arguments": [],
            "judge_verdict": None,
            "risks": [],
            "catalysts": [],
            "thesis": None,
            "confidence": None,
            "agent_statuses": {},
            "errors": [],
            "created_at": datetime.now(UTC),
            "completed_at": None,
        }
        final_graph_state = await self._graph.ainvoke(initial_state)
        return graph_state_to_research_state(final_graph_state)
