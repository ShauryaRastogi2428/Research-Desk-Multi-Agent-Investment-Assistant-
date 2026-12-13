import logging
from datetime import UTC, datetime

import httpx

from app.core.config import get_settings
from app.data_sources.base import FilingsProvider
from app.schemas.data_layer import FilingItem

logger = logging.getLogger(__name__)


class SECEdgarProvider(FilingsProvider):
    """Official SEC EDGAR submissions provider for US-listed companies."""

    SOURCE_NAME = "SEC EDGAR"
    _TARGET_FORMS = {"10-K", "10-Q", "8-K", "20-F", "6-K"}

    def __init__(self) -> None:
        self._ticker_to_cik: dict[str, str] | None = None

    def _headers(self) -> dict[str, str]:
        settings = get_settings()
        return {"User-Agent": settings.sec_edgar_user_agent, "Accept": "application/json"}

    async def _resolve_cik(self, ticker: str) -> str | None:
        if "." in ticker:
            # Non-US exchange suffix (e.g., .NS, .BO, .L) is typically not an SEC EDGAR ticker.
            return None
        if self._ticker_to_cik is None:
            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.get(
                        "https://www.sec.gov/files/company_tickers.json",
                        headers=self._headers(),
                    )
                    resp.raise_for_status()
                    payload = resp.json()
                mapping: dict[str, str] = {}
                for entry in payload.values():
                    tk = str(entry.get("ticker") or "").upper()
                    cik_int = entry.get("cik_str")
                    if tk and cik_int is not None:
                        mapping[tk] = str(cik_int).zfill(10)
                self._ticker_to_cik = mapping
            except Exception as exc:  # noqa: BLE001
                logger.warning("SEC EDGAR ticker map fetch failed: %s", exc)
                return None

        return self._ticker_to_cik.get(ticker.strip().upper())

    async def get_recent_filings(self, ticker: str, limit: int = 10) -> list[FilingItem]:
        cik = await self._resolve_cik(ticker)
        if not cik:
            return []

        url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, headers=self._headers())
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("SEC EDGAR submissions fetch failed for %s: %s", ticker, exc)
            return []

        recent = (data.get("filings") or {}).get("recent") or {}
        forms = recent.get("form") or []
        dates = recent.get("filingDate") or []
        accessions = recent.get("accessionNumber") or []
        primary_docs = recent.get("primaryDocument") or []
        descriptions = recent.get("primaryDocDescription") or []

        retrieved_at = datetime.now(UTC)
        cik_no_zeros = str(int(cik))
        filings: list[FilingItem] = []

        for idx, form in enumerate(forms):
            if form not in self._TARGET_FORMS:
                continue
            accession = accessions[idx] if idx < len(accessions) else ""
            primary_doc = primary_docs[idx] if idx < len(primary_docs) else ""
            if not accession or not primary_doc:
                continue
            accession_compact = accession.replace("-", "")
            doc_url = (
                f"https://www.sec.gov/Archives/edgar/data/"
                f"{cik_no_zeros}/{accession_compact}/{primary_doc}"
            )
            filings.append(
                FilingItem(
                    form_type=str(form),
                    filing_date=dates[idx] if idx < len(dates) else None,
                    accession_number=str(accession),
                    document_url=doc_url,
                    description=descriptions[idx] if idx < len(descriptions) else None,
                    source_name=self.SOURCE_NAME,
                    retrieved_at=retrieved_at,
                )
            )
            if len(filings) >= limit:
                break

        return filings
