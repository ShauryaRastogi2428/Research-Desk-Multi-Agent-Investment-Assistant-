from datetime import UTC, datetime

from fastapi import APIRouter

from app.core.config import get_settings
from app.db.redis import check_redis_health
from app.db.session import check_postgres_health
from app.schemas.health import (
    DatabaseHealth,
    HealthServices,
    LivenessResponse,
    ReadinessResponse,
    RedisHealth,
)

router = APIRouter(tags=["health"])


@router.get("/health", response_model=LivenessResponse)
async def liveness() -> LivenessResponse:
    """Return immediate API liveness status."""
    settings = get_settings()
    return LivenessResponse(
        status="ok",
        app_name=settings.app_name,
        environment=settings.app_env,
        version=settings.app_version,
        timestamp=datetime.now(UTC),
    )


@router.get("/api/health", response_model=ReadinessResponse)
async def readiness() -> ReadinessResponse:
    """Check API, PostgreSQL/pgvector, and Redis connectivity."""
    settings = get_settings()
    db_ok, pgvector_enabled, db_detail = await check_postgres_health()
    redis_ok, redis_detail = await check_redis_health()

    overall_status = "ok" if (db_ok and redis_ok) else "degraded"
    return ReadinessResponse(
        status=overall_status,
        app_name=settings.app_name,
        environment=settings.app_env,
        version=settings.app_version,
        timestamp=datetime.now(UTC),
        services=HealthServices(
            database=DatabaseHealth(
                status="ok" if db_ok else "unavailable",
                pgvector_enabled=pgvector_enabled,
                detail=db_detail,
            ),
            redis=RedisHealth(
                status="ok" if redis_ok else "unavailable",
                detail=redis_detail,
            ),
        ),
    )
