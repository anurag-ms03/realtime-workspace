# backend/app/core/redis_client.py
import redis
from app.core.config import settings

# A single shared connection pool for all Redis usage (blacklist, cache, etc.)
# max_connections caps total concurrent connections app-wide — without this,
# redis-py's default pool grows unbounded under load.
redis_pool = redis.ConnectionPool.from_url(
    settings.REDIS_URL,
    decode_responses=True,
    max_connections=50,
)

redis_client = redis.Redis(connection_pool=redis_pool)