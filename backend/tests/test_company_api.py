from datetime import UTC, datetime
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.api.routes.company import get_data_layer_service
from app.main import app
from app.schemas.data_layer import (
    CompanyDataSnapshot,
    CompanyProfile,
    CompanySearchResult,
    MarketDataBundle,
)
from app.services.data_layer import CompanyNotFoundError


def test_company_search_route() -> None:
    mock_service = AsyncMock()
    mock_service.search_companies.return_value = [
        CompanySearchResult(
            ticker="AAPL",
            name="Apple Inc.",
            exchange="NASDAQ",
            source_name="Yahoo Finance (yfinance)",
        )
    ]
    app.dependency_overrides[get_data_layer_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            resp = client.get("/api/company/search?q=Apple")
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["ticker"] == "AAPL"


def test_company_snapshot_route_returns_200_and_404() -> None:
    now = datetime.now(UTC)
    mock_service = AsyncMock()
    mock_service.get_company_snapshot.return_value = CompanyDataSnapshot(
        query="AAPL",
        profile=CompanyProfile(
            ticker="AAPL",
            name="Apple Inc.",
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
        market_data=MarketDataBundle(
            ticker="AAPL",
            current_price=225.0,
            source_name="Yahoo Finance (yfinance)",
            retrieved_at=now,
        ),
        retrieved_at=now,
    )
    app.dependency_overrides[get_data_layer_service] = lambda: mock_service
    try:
        with TestClient(app) as client:
            ok_resp = client.get("/api/company/AAPL")
    finally:
        app.dependency_overrides.clear()

    assert ok_resp.status_code == 200
    assert ok_resp.json()["profile"]["ticker"] == "AAPL"

    mock_missing = AsyncMock()
    mock_missing.get_company_snapshot.side_effect = CompanyNotFoundError("Not found")
    app.dependency_overrides[get_data_layer_service] = lambda: mock_missing
    try:
        with TestClient(app) as client:
            not_found_resp = client.get("/api/company/UNKNOWNXYZ")
    finally:
        app.dependency_overrides.clear()

    assert not_found_resp.status_code == 404
