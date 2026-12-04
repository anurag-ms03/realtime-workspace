# backend/app/core/token_blacklist.py
from app.core.redis_client import redis_client

BLACKLIST_PREFIX = "blacklisted_jti:"


def blacklist_token(jti: str, ttl_seconds: int) -> None:
    """Add a token's jti to the blacklist with TTL matching token expiry."""
    if ttl_seconds > 0:
        redis_client.setex(f"{BLACKLIST_PREFIX}{jti}", ttl_seconds, "1")


def is_blacklisted(jti: str) -> bool:
    """Returns True if this jti has been blacklisted (i.e. logged out)."""
    return redis_client.exists(f"{BLACKLIST_PREFIX}{jti}") == 1