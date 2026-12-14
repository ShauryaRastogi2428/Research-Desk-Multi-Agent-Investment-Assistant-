from datetime import UTC, datetime, timedelta

from app.data_sources.base import EarningsDataProvider
from app.schemas.agents import (
    AgentFinding,
    EarningsAnalysisResult,
    EarningsStatus,
)
from app.schemas.data_layer import (
    CompanyDataSnapshot,
    CompanyProfile,
    EarningsCalendarData,
    EarningsCandidate,
)


class EarningsIntelligenceAgent:
    """Retrieves, validates, and reconciles next known earnings date without fabrication."""

    AGENT_NAME = "EarningsAgent"

    def __init__(self, earnings_provider: EarningsDataProvider | None = None) -> None:
        self.earnings_provider = earnings_provider

    @staticmethod
    def _normalize_dt(dt: datetime | None) -> datetime | None:
        if dt is None:
            return None
        return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)

    async def analyze(
        self,
        profile: CompanyProfile,
        snapshot: CompanyDataSnapshot | None = None,
    ) -> EarningsAnalysisResult:
        """Analyze earnings calendar data from provider or snapshot with strict status rules."""
        now = datetime.now(UTC)
        calendar: EarningsCalendarData | None = (
            snapshot.earnings_calendar if snapshot is not None else None
        )
        uncertainty_notes: list[str] = []

        if self.earnings_provider is not None:
            try:
                fetched = await self.earnings_provider.get_earnings_calendar(profile.ticker)
                if fetched is not None:
                    calendar = fetched
            except Exception as exc:  # noqa: BLE001
                uncertainty_notes.append(f"Earnings provider error: {exc}")

        if calendar is None:
            return EarningsAnalysisResult(
                ticker=profile.ticker,
                company_name=profile.name,
                status="unavailable",
                status_reason="No earnings calendar provider data retrieved for this ticker.",
                source_name=profile.source_name,
                source_url=profile.source_url,
                retrieved_at=snapshot.retrieved_at if snapshot else now,
                summary=(
                    f"Next earnings date for {profile.name} ({profile.ticker}) is currently "
                    "unavailable from connected sources."
                ),
                uncertainty_notes=uncertainty_notes
                or ["Earnings calendar not returned by market data provider."],
            )

        retrieved_at = self._normalize_dt(calendar.retrieved_at) or now
        if calendar.malformed_fields:
            uncertainty_notes.append(
                f"Malformed provider field(s) ignored: {', '.join(calendar.malformed_fields)}."
            )

        cutoff = now - timedelta(days=1)
        candidates: list[EarningsCandidate] = list(calendar.candidates)
        upcoming: list[tuple[datetime, EarningsCandidate]] = []
        for cand in candidates:
            dt = self._normalize_dt(cand.earnings_date)
            if dt is not None and dt >= cutoff:
                upcoming.append((dt, cand))

        direct_next = self._normalize_dt(calendar.next_earnings_date)
        if direct_next is not None and direct_next >= cutoff and not upcoming:
            upcoming.append(
                (
                    direct_next,
                    EarningsCandidate(
                        source_name=calendar.source_name,
                        source_url=calendar.source_url,
                        earnings_date=direct_next,
                        window_start=self._normalize_dt(calendar.window_start),
                        window_end=self._normalize_dt(calendar.window_end),
                        is_estimated=calendar.is_estimated,
                        retrieved_at=retrieved_at,
                    ),
                )
            )

        upcoming.sort(key=lambda item: item[0])
        win_start = self._normalize_dt(calendar.window_start)
        win_end = self._normalize_dt(calendar.window_end)

        status: EarningsStatus
        status_reason: str
        next_date: datetime | None = upcoming[0][0] if upcoming else None

        if len(upcoming) >= 2:
            earliest = upcoming[0][0]
            latest = upcoming[-1][0]
            spread_days = (latest - earliest).total_seconds() / 86400.0
            if spread_days > 3.0:
                status = "conflicting"
                status_reason = (
                    f"Provider sources report conflicting upcoming dates spanning {spread_days:.1f} days "
                    f"({earliest.strftime('%Y-%m-%d')} vs {latest.strftime('%Y-%m-%d')})."
                )
                uncertainty_notes.append(status_reason)
            elif calendar.is_estimated is True:
                status = "partial"
                status_reason = (
                    "Multiple provider signals align, but Yahoo Finance marks the date as an estimate."
                )
            else:
                status = "verified"
                status_reason = (
                    f"Confirmed across {len(upcoming)} provider signals within {spread_days:.1f} day(s)."
                )
        elif len(upcoming) == 1:
            sole_cand = upcoming[0][1]
            is_est = (
                sole_cand.is_estimated
                if sole_cand.is_estimated is not None
                else calendar.is_estimated
            )
            if win_start and win_end and (win_end - win_start).days > 14:
                status = "conflicting"
                status_reason = (
                    f"Earnings window spans {(win_end - win_start).days} days "
                    f"({win_start.strftime('%Y-%m-%d')} to {win_end.strftime('%Y-%m-%d')})."
                )
                uncertainty_notes.append(status_reason)
            elif is_est is True:
                status = "partial"
                status_reason = "Upcoming earnings date is flagged by provider as an estimate."
                uncertainty_notes.append(status_reason)
            elif is_est is False:
                status = "verified"
                status_reason = "Provider reports a confirmed upcoming earnings date."
            else:
                status = "partial"
                status_reason = (
                    "Single-source upcoming earnings date retrieved; confirmation flag unavailable."
                )
        elif win_start is not None or win_end is not None:
            future_win = (win_end or win_start)
            if future_win is not None and future_win >= cutoff:
                status = "partial"
                status_reason = "Only an estimated earnings window is available without a firm date."
            else:
                status = "unavailable"
                status_reason = "No upcoming earnings date found in provider data."
        elif calendar.past_earnings or calendar.eps_estimate is not None:
            status = "partial"
            status_reason = (
                "No upcoming earnings date reported; historical earnings or consensus EPS estimate available."
            )
            uncertainty_notes.append(status_reason)
        else:
            status = "unavailable"
            status_reason = "No upcoming or historical earnings calendar data returned by provider."
            uncertainty_notes.append(status_reason)

        findings: list[AgentFinding] = []
        if next_date is not None:
            date_str = next_date.strftime("%Y-%m-%d")
            findings.append(
                AgentFinding(
                    id="earn-fact-1",
                    agent_name=self.AGENT_NAME,
                    claim_type="FACT",
                    statement=(
                        f"Next known earnings date for {profile.ticker} is {date_str} "
                        f"(status: {status})."
                    ),
                    metric_name="next_earnings_date",
                    metric_value=date_str,
                    unit="UTC date",
                    source_name=calendar.source_name,
                    source_url=calendar.source_url,
                    source_date=retrieved_at,
                    confidence=0.92 if status == "verified" else (0.75 if status == "partial" else 0.55),
                )
            )
        if calendar.eps_estimate is not None:
            findings.append(
                AgentFinding(
                    id="earn-fact-2",
                    agent_name=self.AGENT_NAME,
                    claim_type="FACT",
                    statement=f"Consensus EPS estimate for upcoming earnings is {calendar.eps_estimate:.2f}.",
                    metric_name="eps_estimate",
                    metric_value=calendar.eps_estimate,
                    unit=profile.currency or "EPS",
                    source_name=calendar.source_name,
                    source_url=calendar.source_url,
                    source_date=retrieved_at,
                    confidence=0.82,
                )
            )
        if calendar.past_earnings:
            latest_past = calendar.past_earnings[0]
            if latest_past.reported_eps is not None:
                surp_txt = (
                    f" (surprise {latest_past.surprise_pct:+.2f}%)"
                    if latest_past.surprise_pct is not None
                    else ""
                )
                findings.append(
                    AgentFinding(
                        id="earn-fact-3",
                        agent_name=self.AGENT_NAME,
                        claim_type="FACT",
                        statement=(
                            f"Most recent reported earnings ({latest_past.earnings_date.strftime('%Y-%m-%d')}): "
                            f"EPS {latest_past.reported_eps:.2f}{surp_txt}."
                        ),
                        metric_name="last_reported_eps",
                        metric_value=latest_past.reported_eps,
                        unit=profile.currency or "EPS",
                        source_name=calendar.source_name,
                        source_url=calendar.source_url,
                        source_date=latest_past.earnings_date,
                        confidence=0.9,
                    )
                )

        if next_date is not None:
            summary = (
                f"Next known earnings date for {profile.name} ({profile.ticker}): "
                f"{next_date.strftime('%Y-%m-%d')} ({status}). {status_reason}"
            )
        else:
            summary = (
                f"Next upcoming earnings date for {profile.name} ({profile.ticker}) is {status}. "
                f"{status_reason}"
            )

        return EarningsAnalysisResult(
            ticker=profile.ticker,
            company_name=profile.name,
            next_earnings_date=next_date,
            earnings_window_start=win_start,
            earnings_window_end=win_end,
            is_estimated=calendar.is_estimated,
            status=status,
            status_reason=status_reason,
            source_name=calendar.source_name,
            source_url=calendar.source_url,
            retrieved_at=retrieved_at,
            eps_estimate=calendar.eps_estimate,
            revenue_estimate=calendar.revenue_estimate,
            candidates=candidates,
            past_earnings=calendar.past_earnings,
            summary=summary,
            findings=findings,
            uncertainty_notes=uncertainty_notes,
        )
