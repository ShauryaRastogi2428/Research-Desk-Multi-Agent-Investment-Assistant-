from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.schemas.data_layer import (
    CompanyDataSnapshot,
    CompanySearchResult,
    NewsArticleItem,
)
from app.schemas.memory import ResearchRunSummary
from app.services.data_layer import CompanyNotFoundError, DataLayerService
from app.services.research_service import ResearchService, get_research_service

router = APIRouter(prefix="/api/company", tags=["company"])


def get_data_layer_service() -> DataLayerService:
    """FastAPI dependency returning the data layer service."""
    return DataLayerService()


DataLayerDep = Annotated[DataLayerService, Depends(get_data_layer_service)]
ResearchServiceDep = Annotated[ResearchService, Depends(get_research_service)]


@router.get("/search", response_model=list[CompanySearchResult])
async def search_companies(
    service: DataLayerDep,
    q: str = Query(..., min_length=1, description="Company name or ticker symbol"),
    limit: int = Query(8, ge=1, le=20),
) -> list[CompanySearchResult]:
    """Search for matching public companies or tickers."""
    return await service.search_companies(query=q, limit=limit)


@router.get("/{ticker}", response_model=CompanyDataSnapshot)
async def get_company_snapshot(
    ticker: str,
    service: DataLayerDep,
    period: str = Query("6mo", pattern="^(1mo|3mo|6mo|1y|2y|5y)$"),
    news_limit: int = Query(15, ge=1, le=30),
) -> CompanyDataSnapshot:
    """Return structured profile, market, financial, news, and filing data for a company."""
    try:
        return await service.get_company_snapshot(
            ticker_or_query=ticker, period=period, news_limit=news_limit
        )
    except CompanyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{ticker}/news", response_model=list[NewsArticleItem])
async def get_company_news(
    ticker: str,
    service: DataLayerDep,
    limit: int = Query(15, ge=1, le=30),
) -> list[NewsArticleItem]:
    """Return deduplicated recent news articles for a ticker."""
    return await service.get_company_news(ticker=ticker, limit=limit)


@router.get("/{ticker}/history", response_model=list[ResearchRunSummary])
async def get_company_research_history(
    ticker: str,
    research_service: ResearchServiceDep,
    limit: int = Query(20, ge=1, le=50),
) -> list[ResearchRunSummary]:
    """Return historical research runs for a ticker, newest first."""
    return await research_service.get_company_history(ticker=ticker, limit=limit)
