"""Redis connection helper used for caching search results."""

import redis

from app.core.config import settings

_redis_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    """Return a lazily-created, process-wide Redis client.

    :returns: A configured :class:`redis.Redis` instance that decodes
        responses to ``str``.
    """
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _redis_client
