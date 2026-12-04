# backend/app/core/rate_limit.py
from app.core.redis_client import redis_client

RATE_LIMIT_PREFIX = "ratelimit:"


def check_rate_limit(identifier: str, limit: int, window_seconds: int) -> tuple[bool, int]:
    """
    Fixed-window rate limiter.

    Returns (allowed, remaining).

    Uses INCR + EXPIRE: the first request in a window creates the counter and
    sets its TTL; subsequent requests just increment. When the TTL expires the
    key vanishes and the window resets. Simple and cheap — one round trip via
    a pipeline — at the cost of allowing bursts at window boundaries (a client
    can spend its full quota at the end of one window and again at the start
    of the next).
    """
    key = f"{RATE_LIMIT_PREFIX}{identifier}"

    pipe = redis_client.pipeline()
    pipe.incr(key)
    pipe.ttl(key)
    count, ttl = pipe.execute()

    # TTL of -1 means the key exists with no expiry set (i.e. we just created
    # it via INCR). Set the window now.
    if ttl == -1:
        redis_client.expire(key, window_seconds)

    remaining = max(limit - count, 0)
    return count <= limit, remaining