from pydantic import BaseModel

from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.agents import AgentFinding, NewsAnalysisResult, NewsEventItem
from app.schemas.data_layer import NewsArticleItem


class _NewsSynthesis(BaseModel):
    overall_sentiment: str
    summary: str
    events: list[NewsEventItem]
    uncertainty_notes: list[str]


_EVENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "earnings": ("earnings", "quarter", "q1", "q2", "q3", "q4", "revenue", "profit", "results"),
    "contract": ("contract", "order", "deal", "award", "partnership", "agreement"),
    "product_launch": ("launch", "unveil", "release", "rollout", "new product"),
    "regulatory": ("sec", "sebi", "regulator", "antitrust", "approval", "fine", "lawsuit"),
    "m_and_a": ("acquire", "acquisition", "merger", "stake", "buyout", "joint venture"),
    "governance": ("ceo", "board", "resign", "audit", "governance", "fraud"),
    "macro_industry": ("tariff", "oil", "crude", "inflation", "interest rate", "industry"),
}

_POSITIVE_CUES = (
    "beat",
    "growth",
    "surge",
    "record",
    "expand",
    "approval",
    "win",
    "upgrade",
    "strong",
    "profit rises",
)
_NEGATIVE_CUES = (
    "miss",
    "drop",
    "decline",
    "probe",
    "fine",
    "lawsuit",
    "downgrade",
    "cut",
    "weak",
    "loss",
    "fall",
)


class NewsAgent:
    """Classifies recent news events and separates source facts from interpretation."""

    AGENT_NAME = "NewsAgent"

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client or get_llm_client()

    async def analyze(
        self, ticker: str, company_name: str, articles: list[NewsArticleItem]
    ) -> NewsAnalysisResult:
        if not articles:
            return NewsAnalysisResult(
                ticker=ticker,
                overall_sentiment="insufficient_data",
                summary=f"No recent news articles were retrieved for {company_name} ({ticker}).",
                events=[],
                findings=[],
                uncertainty_notes=[
                    "No recent news articles available for sentiment/event analysis."
                ],
                llm_used=False,
            )

        selected = articles[:10]
        events: list[NewsEventItem] = []
        uncertainty_notes: list[str] = []
        llm_used = False
        overall_sentiment = "neutral"
        summary = ""

        if self.llm_client.is_configured:
            articles_text = "\n".join(
                f"- Title: {a.title} | Source: {a.source_name} | "
                f"Date: {a.published_at.isoformat() if a.published_at else 'unknown'} | "
                f"URL: {a.url}"
                for a in selected
            )
            synthesis = await self.llm_client.generate_structured(
                system_prompt=(
                    "You are NewsAgent for The Research Desk. Classify ONLY the provided articles. "
                    "Never invent URLs, dates, or events. Keep fact_summary strictly factual."
                ),
                user_prompt=(
                    f"Company: {company_name} ({ticker})\nArticles:\n{articles_text}\n"
                    "Classify each article's event_type, affected_area, direction, importance, "
                    "fact_summary, and interpretation."
                ),
                response_model=_NewsSynthesis,
            )
            if synthesis is not None and synthesis.events:
                llm_used = True
                events = synthesis.events
                summary = synthesis.summary
                uncertainty_notes.extend(synthesis.uncertainty_notes)
                if synthesis.overall_sentiment in {
                    "positive",
                    "negative",
                    "neutral",
                    "mixed",
                    "insufficient_data",
                }:
                    overall_sentiment = synthesis.overall_sentiment

        if not events:
            events, overall_sentiment, summary = self._deterministic_classify(
                ticker, company_name, selected
            )

        findings: list[AgentFinding] = []
        for idx, ev in enumerate(events[:6], start=1):
            findings.append(
                AgentFinding(
                    id=f"news-fact-{idx}",
                    agent_name=self.AGENT_NAME,
                    claim_type="FACT",
                    statement=ev.fact_summary,
                    source_name=ev.source_name,
                    source_url=ev.url,
                    source_date=ev.published_at,
                    confidence=0.85,
                )
            )

        findings.append(
            AgentFinding(
                id="news-interp-1",
                agent_name=self.AGENT_NAME,
                claim_type="INTERPRETATION",
                statement=summary,
                source_name="Aggregated News Sources",
                confidence=0.65,
            )
        )

        missing_dates = sum(1 for a in selected if a.published_at is None)
        if missing_dates:
            uncertainty_notes.append(
                f"{missing_dates} of {len(selected)} articles lacked explicit "
                "publication timestamps."
            )

        return NewsAnalysisResult(
            ticker=ticker,
            overall_sentiment=overall_sentiment,  # type: ignore[arg-type]
            summary=summary,
            events=events,
            findings=findings,
            uncertainty_notes=list(dict.fromkeys(uncertainty_notes)),
            llm_used=llm_used,
        )

    @staticmethod
    def _deterministic_classify(
        ticker: str, company_name: str, articles: list[NewsArticleItem]
    ) -> tuple[list[NewsEventItem], str, str]:
        events: list[NewsEventItem] = []
        pos_count = 0
        neg_count = 0

        for article in articles:
            lower = f"{article.title} {article.summary or ''}".lower()
            event_type = "general"
            for candidate_type, keywords in _EVENT_KEYWORDS.items():
                if any(kw in lower for kw in keywords):
                    event_type = candidate_type
                    break

            has_pos = any(cue in lower for cue in _POSITIVE_CUES)
            has_neg = any(cue in lower for cue in _NEGATIVE_CUES)
            if has_pos and not has_neg:
                direction = "positive"
                pos_count += 1
            elif has_neg and not has_pos:
                direction = "negative"
                neg_count += 1
            elif has_pos and has_neg:
                direction = "mixed"
            else:
                direction = "neutral"

            importance = (
                "high"
                if event_type in {"earnings", "regulatory", "m_and_a", "governance"}
                else "medium"
            )
            pub_str = (
                article.published_at.strftime("%Y-%m-%d")
                if article.published_at
                else "date unavailable"
            )
            events.append(
                NewsEventItem(
                    title=article.title,
                    url=article.url,
                    source_name=article.source_name,
                    published_at=article.published_at,
                    event_type=event_type,  # type: ignore[arg-type]
                    affected_area=event_type.replace("_", " ").title(),
                    direction=direction,  # type: ignore[arg-type]
                    importance=importance,  # type: ignore[arg-type]
                    fact_summary=f"[{article.source_name}, {pub_str}] {article.title}",
                    interpretation=(
                        f"Headline classified as {event_type.replace('_', ' ')} with "
                        f"{direction} directional cues."
                    ),
                )
            )

        if pos_count > neg_count and pos_count > 0:
            sentiment = "positive" if neg_count == 0 else "mixed"
        elif neg_count > pos_count and neg_count > 0:
            sentiment = "negative" if pos_count == 0 else "mixed"
        elif pos_count > 0 and neg_count > 0:
            sentiment = "mixed"
        else:
            sentiment = "neutral"

        summary = (
            f"Analyzed {len(events)} recent articles for {company_name} ({ticker}); "
            f"overall headline tone is {sentiment} ({pos_count} positive, {neg_count} negative)."
        )
        return events, sentiment, summary
