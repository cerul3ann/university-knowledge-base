import os
import uuid

import pytest
import redis as redis_lib

from app.services.search_service import invalidate_search_cache

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_LIVE_REDIS_TESTS", "").lower() != "true",
    reason="Set RUN_LIVE_REDIS_TESTS=true to run the live Redis cache test.",
)


def test_invalidation_removes_only_scoped_search_keys():
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    client = redis_lib.Redis.from_url(redis_url, decode_responses=True)

    run_id = uuid.uuid4().hex
    scoped_prefix = f"search:livetest:{run_id}:"
    scoped_keys = [f"{scoped_prefix}{i}" for i in range(3)]
    guard_key = f"livetest-guard:{run_id}"

    try:
        client.ping()

        for key in scoped_keys:
            client.set(key, "cached-result")
        client.set(guard_key, "keep-me")

        assert all(client.exists(key) for key in scoped_keys)

        invalidate_search_cache(prefix=scoped_prefix)

        assert not any(client.exists(key) for key in scoped_keys)
        assert client.exists(guard_key)
    finally:
        client.delete(guard_key, *scoped_keys)
        client.close()
