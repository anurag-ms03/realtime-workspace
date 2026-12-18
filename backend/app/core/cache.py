# backend/app/core/cache.py
import json
import functools
from typing import Optional, Callable, Any
from app.core.redis_client import redis_client
from app.core.metrics import CACHE_REQUESTS

CACHE_PREFIX = "cache:"


def cache_get(key: str) -> Optional[dict]:
    raw = redis_client.get(f"{CACHE_PREFIX}{key}")
    CACHE_REQUESTS.labels(result="hit" if raw else "miss").inc()
    return json.loads(raw) if raw else None

def cache_set(key: str, value: Any, ttl_seconds: int = 60) -> None:
    redis_client.setex(f"{CACHE_PREFIX}{key}", ttl_seconds, json.dumps(value, default=str))


def cache_delete(key: str) -> None:
    redis_client.delete(f"{CACHE_PREFIX}{key}")


def cache_delete_pattern(pattern: str) -> None:
    """Delete all keys matching a pattern, e.g. 'workspace:*:detail'.
    Uses SCAN (not KEYS) so it doesn't block Redis on large keyspaces."""
    cursor = 0
    while True:
        cursor, keys = redis_client.scan(cursor, match=f"{CACHE_PREFIX}{pattern}", count=100)
        if keys:
            redis_client.delete(*keys)
        if cursor == 0:
            break