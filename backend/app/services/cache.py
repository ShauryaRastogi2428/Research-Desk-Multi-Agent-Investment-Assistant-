import json
import logging
from typing import Any

from redis.asyncio import Redis

from app.db.redis import get_redis_client

logger = logging.getLogger(__name__)


class CacheService:
    """Redis-backed JSON cache with graceful fallback when Redis is unavailable."""

    def __init__(self, client: Redis | None = None) -> None:
        self._client = client

    def _get_client(self) -> Redis:
        return self._client if self._client is not None else get_redis_client()

    async def get_json(self, key: str) -> Any | None:
        """Fetch a JSON-serialized value from Redis, returning None on miss or error."""
        try:
            raw = await self._get_client().get(key)
            if raw is None:
                return None
            return json.loads(raw)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis cache get failed for key %s: %s", key, exc)
            return None

    async def set_json(self, key: str, value: Any, ttl_seconds: int) -> bool:
        """Store a JSON-serialized value in Redis with TTL, returning False on error."""
        try:
            payload = json.dumps(value, default=str)
            await self._get_client().set(key, payload, ex=ttl_seconds)
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis cache set failed for key %s: %s", key, exc)
            return False

    async def delete(self, key: str) -> bool:
        """Delete a cached key from Redis, returning False on error."""
        try:
            await self._get_client().delete(key)
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis cache delete failed for key %s: %s", key, exc)
            return False
