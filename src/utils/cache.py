"""Caching utilities for the application."""

from typing import Any, Optional, Callable
from functools import wraps
import hashlib
import json
from datetime import datetime, timedelta
from cachetools import TTLCache
import structlog

from src.core.config import settings

logger = structlog.get_logger()

# In-memory cache (used when Redis is not available)
_memory_cache: TTLCache = TTLCache(maxsize=1000, ttl=settings.cache_ttl_seconds)


def get_cache_key(*args, **kwargs) -> str:
    """Generate a cache key from arguments."""
    key_data = json.dumps({"args": args, "kwargs": kwargs}, sort_keys=True, default=str)
    return hashlib.md5(key_data.encode()).hexdigest()


class CacheManager:
    """Manager for caching operations."""

    def __init__(self):
        self._redis = None
        self._use_redis = False
        self._init_redis()

    def _init_redis(self):
        """Initialize Redis connection if available."""
        if settings.redis_url:
            try:
                import redis.asyncio as redis

                self._redis = redis.from_url(settings.redis_url)
                self._use_redis = True
                logger.info("Redis cache initialized")
            except Exception as e:
                logger.warning("Redis initialization failed, using memory cache", error=str(e))
                self._use_redis = False

    async def get(self, key: str) -> Optional[Any]:
        """Get a value from cache."""
        if self._use_redis:
            try:
                value = await self._redis.get(key)
                if value:
                    return json.loads(value)
            except Exception as e:
                logger.warning("Redis get failed", error=str(e))

        return _memory_cache.get(key)

    async def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
    ) -> bool:
        """Set a value in cache."""
        ttl = ttl or settings.cache_ttl_seconds

        if self._use_redis:
            try:
                await self._redis.setex(key, ttl, json.dumps(value, default=str))
                return True
            except Exception as e:
                logger.warning("Redis set failed", error=str(e))

        _memory_cache[key] = value
        return True

    async def delete(self, key: str) -> bool:
        """Delete a value from cache."""
        if self._use_redis:
            try:
                await self._redis.delete(key)
            except Exception as e:
                logger.warning("Redis delete failed", error=str(e))

        if key in _memory_cache:
            del _memory_cache[key]

        return True

    async def clear(self) -> bool:
        """Clear all cached values."""
        if self._use_redis:
            try:
                await self._redis.flushdb()
            except Exception as e:
                logger.warning("Redis flush failed", error=str(e))

        _memory_cache.clear()
        return True


# Global cache manager
_cache_manager: Optional[CacheManager] = None


def get_cache() -> CacheManager:
    """Get the global cache manager."""
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = CacheManager()
    return _cache_manager


def cached(ttl: Optional[int] = None, prefix: str = ""):
    """
    Decorator for caching function results.

    Args:
        ttl: Time-to-live in seconds (default from settings)
        prefix: Prefix for cache keys

    Usage:
        @cached(ttl=300, prefix="restaurants")
        async def get_restaurants(location):
            ...
    """
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Generate cache key
            key = f"{prefix}:{func.__name__}:{get_cache_key(*args, **kwargs)}"

            # Try to get from cache
            cache = get_cache()
            cached_value = await cache.get(key)

            if cached_value is not None:
                logger.debug("Cache hit", key=key)
                return cached_value

            # Execute function and cache result
            logger.debug("Cache miss", key=key)
            result = await func(*args, **kwargs)

            await cache.set(key, result, ttl)
            return result

        return wrapper
    return decorator
