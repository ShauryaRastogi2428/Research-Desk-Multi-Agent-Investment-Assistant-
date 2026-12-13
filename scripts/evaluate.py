"""Offline reproducible evaluation script for The Research Desk pipeline."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock

from app.agents.competitor import CompetitorAgent
from app.agents.financial import FinancialAgent
from app.agents.news import NewsAgent
from app.agents.technical import TechnicalAgent
from app.agents.thesis import ThesisAgent
from app.graph.orchestrator import ResearchOrchestrator
from app.llm.openai_client import NoOpLLMClient
from app.schemas.data_layer import (
    CompanyDataSnapshot,
    CompanyProfile,
    FinancialStatementSnapshot,
    MarketDataBundle,
    NewsArticleItem,
    PriceBar,
)


async def run_evaluation() -> int:
    dataset_path = Path(__file__).with_name("eval_dataset.json")
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))
    now = datetime.now(UTC)
    bars = [
        PriceBar(
            date=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=i),
            open=100.0 + i * 0.4,
            high=101.0 + i * 0.4,
            low=99.0 + i * 0.4,
            close=100.5 + i * 0.4,
            volume=1_000_000.0,
        )
        for i in range(45)
    ]

    failures = 0
    for case in cases:
        snapshot = CompanyDataSnapshot(
            query=case["query"],
            profile=CompanyProfile(
                ticker=case["ticker"],
                name=case["name"],
                currency=case["currency"],
                source_name="Evaluation Fixture",
                retrieved_at=now,
            ),
            market_data=MarketDataBundle(
                ticker=case["ticker"],
                current_price=case["current_price"],
                currency=case["currency"],
                financials=FinancialStatementSnapshot(
                    period="TTM",
                    revenue=case["revenue"],
                    operating_margin=case["operating_margin"],
                    free_cash_flow=case["free_cash_flow"],
                    currency=case["currency"],
                ),
                annual_financials=[
                    FinancialStatementSnapshot(
                        period="2025-12-31", revenue=case["annual_revenues"][0]
                    ),
                    FinancialStatementSnapshot(
                        period="2024-12-31", revenue=case["annual_revenues"][1]
                    ),
                ],
                price_history=bars,
                source_name="Evaluation Fixture",
                retrieved_at=now,
            ),
            news=[
                NewsArticleItem(
                    title=t,
                    url=f"https://example.com/{case['id']}/{idx}",
                    source_name="Reuters",
                    published_at=now,
                    provider="Eval",
                    retrieved_at=now,
                )
                for idx, t in enumerate(case["news_titles"])
            ],
            retrieved_at=now,
        )

        dl = AsyncMock()
        dl.get_company_snapshot.return_value = snapshot
        comp_lookup = AsyncMock()
        comp_lookup.get_company_profile.return_value = None

        orch = ResearchOrchestrator(
            data_layer=dl,
            financial_agent=FinancialAgent(llm_client=NoOpLLMClient()),
            news_agent=NewsAgent(llm_client=NoOpLLMClient()),
            technical_agent=TechnicalAgent(llm_client=NoOpLLMClient()),
            competitor_agent=CompetitorAgent(
                lookup_provider=comp_lookup,
                market_provider=AsyncMock(),
                llm_client=NoOpLLMClient(),
            ),
            thesis_agent=ThesisAgent(llm_client=NoOpLLMClient()),
        )
        state = await orch.run(case["query"], ticker=case["ticker"])
        score = state.confidence.total_score if state.confidence else 0.0
        ungrounded = (
            state.evidence_summary.ungrounded_findings_count if state.evidence_summary else -1
        )
        has_contras = len(state.contradictions) > 0

        ok = (
            state.status == "completed"
            and score >= case["expect_min_confidence"]
            and ungrounded == 0
            and has_contras == case["expect_contradictions"]
        )
        print(
            f"[{'PASS' if ok else 'FAIL'}] {case['id']}: status={state.status} "
            f"confidence={score} contradictions={len(state.contradictions)} ungrounded={ungrounded}"
        )
        if not ok:
            failures += 1

    return failures


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run_evaluation()))
