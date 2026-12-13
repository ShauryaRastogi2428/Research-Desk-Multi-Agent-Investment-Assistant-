from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class LivenessResponse(BaseModel):
    """Lightweight liveness check payload."""

    status: Literal["ok"]
    app_name: str
    environment: str
    version: str
    timestamp: datetime


class DatabaseHealth(BaseModel):
    """PostgreSQL and pgvector connectivity status."""

    status: Literal["ok", "unavailable"]
    pgvector_enabled: bool
    detail: str


class RedisHealth(BaseModel):
    """Redis connectivity status."""

    status: Literal["ok", "unavailable"]
    detail: str


class HealthServices(BaseModel):
    """Aggregated backend dependency checks."""

    database: DatabaseHealth
    redis: RedisHealth


class ReadinessResponse(BaseModel):
    """Full backend readiness payload including PostgreSQL and Redis."""

    status: Literal["ok", "degraded"]
    app_name: str
    environment: str
    version: str
    timestamp: datetime
    services: HealthServices
