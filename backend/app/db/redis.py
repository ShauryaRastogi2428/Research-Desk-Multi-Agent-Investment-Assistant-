from redis.asyncio import Redis, from_url

from app.core.config import get_settings

_redis_client: Redis | None = None


def get_redis_client() -> Redis:
    """Return the lazily initialized async Redis client."""
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _redis_client


async def close_redis_client() -> None:
    """Close the Redis client during application shutdown."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


async def check_redis_health() -> tuple[bool, str]:
    """Check Redis connectivity using PING."""
    try:
        client = get_redis_client()
        pong = await client.ping()
        if pong:
            return True, "Connected"
        return False, "Redis PING returned falsy response"
    except Exception as exc:  # noqa: BLE001
        reason = str(exc).strip() or type(exc).__name__
        return False, f"Redis connection failed: {reason}"
