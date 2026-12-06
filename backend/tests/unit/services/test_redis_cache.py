"""
backend/tests/unit/services/test_redis_cache.py

Unit tests for Redis cache client factory, fail-open ping guard, and shutdown cleanup.
"""
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from redis.asyncio import Redis
from redis.exceptions import RedisError
import app.services.cache.redis_cache as redis_cache_module
from app.services.cache.redis_cache import (
    get_redis_client,
    ping_redis,
    close_redis_client,
    UpstashRedisError,
    UpstashRedisRestClient,
)


def test_get_redis_client_singleton():
    """Test that get_redis_client returns an Upstash singleton when REDIS_URL is unset."""
    with patch("app.services.cache.redis_cache._redis_client", None), \
         patch("app.services.cache.redis_cache.settings.REDIS_URL", None):
        client1 = get_redis_client()
        client2 = get_redis_client()
        assert client1 is client2
        assert isinstance(client1, UpstashRedisRestClient)
    redis_cache_module._redis_client = None


def test_get_redis_client_tcp_singleton():
    """Test that get_redis_client returns a standard redis.asyncio.Redis client when REDIS_URL is set."""
    with patch("app.services.cache.redis_cache._redis_client", None), \
         patch("app.services.cache.redis_cache.settings.REDIS_URL", "redis://localhost:6379/0"):
        client1 = get_redis_client()
        client2 = get_redis_client()
        assert client1 is client2
        assert isinstance(client1, Redis)
    redis_cache_module._redis_client = None


def test_ping_redis_disabled():
    """Test that ping_redis returns False immediately when RAG_CACHE_ENABLED is False."""
    async def _run():
        with patch("app.services.cache.redis_cache.settings.RAG_CACHE_ENABLED", False):
            result = await ping_redis()
            assert result is False

    asyncio.run(_run())


def test_ping_redis_missing_credentials():
    """Test that ping_redis returns False when both REDIS_URL and Upstash credentials are missing."""
    async def _run():
        with patch("app.services.cache.redis_cache.settings.RAG_CACHE_ENABLED", True), \
             patch("app.services.cache.redis_cache.settings.REDIS_URL", None), \
             patch("app.services.cache.redis_cache.settings.UPSTASH_REDIS_REST_URL", ""), \
             patch("app.services.cache.redis_cache.settings.UPSTASH_REDIS_REST_TOKEN", ""):
            result = await ping_redis()
            assert result is False

    asyncio.run(_run())


def test_ping_redis_success():
    """Test that ping_redis returns True when Redis responds to ping."""
    async def _run():
        mock_r_client = MagicMock()
        mock_r_client.ping = AsyncMock(return_value=True)

        with patch("app.services.cache.redis_cache.settings.RAG_CACHE_ENABLED", True), \
             patch("app.services.cache.redis_cache.settings.UPSTASH_REDIS_REST_URL", "https://mock.upstash.io"), \
             patch("app.services.cache.redis_cache.settings.UPSTASH_REDIS_REST_TOKEN", "mock-token"), \
             patch("app.services.cache.redis_cache.get_redis_client", return_value=mock_r_client):
            result = await ping_redis()
            assert result is True
            mock_r_client.ping.assert_called_once()

    asyncio.run(_run())


def test_ping_redis_failure_fail_open():
    """Test that ping_redis catches UpstashRedisError, logs warning, and returns False (fail open)."""
    async def _run():
        # Old RedisError test:
        # mock_r_client.ping = AsyncMock(side_effect=RedisError("Connection refused"))
        mock_r_client = MagicMock()
        mock_r_client.ping = AsyncMock(side_effect=UpstashRedisError("Connection refused"))

        with patch("app.services.cache.redis_cache.settings.RAG_CACHE_ENABLED", True), \
             patch("app.services.cache.redis_cache.settings.UPSTASH_REDIS_REST_URL", "https://mock.upstash.io"), \
             patch("app.services.cache.redis_cache.settings.UPSTASH_REDIS_REST_TOKEN", "mock-token"), \
             patch("app.services.cache.redis_cache.get_redis_client", return_value=mock_r_client):
            result = await ping_redis()
            assert result is False

    asyncio.run(_run())


def test_close_redis_client():
    """Test that close_redis_client closes the active connection cleanly."""
    async def _run():
        mock_r_client = MagicMock()
        mock_r_client.aclose = AsyncMock()

        with patch("app.services.cache.redis_cache._redis_client", mock_r_client):
            await close_redis_client()
            mock_r_client.aclose.assert_called_once()

    asyncio.run(_run())


def test_ping_redis_tcp_success_and_fail_open():
    """Test that ping_redis supports REDIS_URL and fails open on RedisError."""
    async def _run():
        mock_r_client = MagicMock()
        mock_r_client.ping = AsyncMock(return_value=True)

        with patch("app.services.cache.redis_cache.settings.RAG_CACHE_ENABLED", True), \
             patch("app.services.cache.redis_cache.settings.REDIS_URL", "redis://localhost:6379/0"), \
             patch("app.services.cache.redis_cache.get_redis_client", return_value=mock_r_client):
            assert await ping_redis() is True

        mock_r_client.ping = AsyncMock(side_effect=RedisError("Connection refused"))
        with patch("app.services.cache.redis_cache.settings.RAG_CACHE_ENABLED", True), \
             patch("app.services.cache.redis_cache.settings.REDIS_URL", "redis://localhost:6379/0"), \
             patch("app.services.cache.redis_cache.get_redis_client", return_value=mock_r_client):
            assert await ping_redis() is False

    asyncio.run(_run())
