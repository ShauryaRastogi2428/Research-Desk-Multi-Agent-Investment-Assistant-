from unittest.mock import AsyncMock

import pytest

from app.services.cache import CacheService


@pytest.mark.asyncio
async def test_cache_get_and_set_json() -> None:
    mock_redis = AsyncMock()
    mock_redis.get.return_value = '{"ticker": "AAPL", "price": 200.5}'
    cache = CacheService(client=mock_redis)

    ok = await cache.set_json("k1", {"ticker": "AAPL", "price": 200.5}, ttl_seconds=60)
    assert ok is True
    mock_redis.set.assert_awaited_once()

    val = await cache.get_json("k1")
    assert val == {"ticker": "AAPL", "price": 200.5}


@pytest.mark.asyncio
async def test_cache_graceful_bypass_when_redis_unavailable() -> None:
    mock_redis = AsyncMock()
    mock_redis.get.side_effect = ConnectionError("Redis offline")
    mock_redis.set.side_effect = ConnectionError("Redis offline")
    cache = CacheService(client=mock_redis)

    assert await cache.get_json("missing") is None
    assert await cache.set_json("missing", {"a": 1}, ttl_seconds=60) is False
