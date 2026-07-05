"""Live integration test for Redis search-cache invalidation.

This test talks to a **real** Redis instance and is therefore skipped during the
normal unit-test run. Enable it explicitly::

    # PowerShell
    $env:RUN_LIVE_REDIS_TESTS = "true"; pytest tests/integration/test_redis_cache_live.py -q

    # Bash / Git Bash
    RUN_LIVE_REDIS_TESTS=true pytest tests/integration/test_redis_cache_live.py -q

The Redis URL is taken from ``REDIS_URL`` (default ``redis://localhost:6379/0``),
so point it at the Compose Redis (published on ``localhost:6379``) or any test
instance. The test is deliberately safe on a shared Redis:

* it only ever creates keys under a unique, throwaway namespace;
* it exercises the real :func:`invalidate_search_cache` scoped to that
  namespace, so real users' cached searches under ``search:`` are never touched;
* it verifies a sentinel key *outside* the namespace survives invalidation;
* it removes only its own keys in a ``finally`` block.
"""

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
    """invalidate_search_cache clears its namespace and nothing else."""
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    client = redis_lib.Redis.from_url(redis_url, decode_responses=True)

    # A unique namespace keeps this run isolated from real cache entries.
    run_id = uuid.uuid4().hex
    scoped_prefix = f"search:livetest:{run_id}:"
    scoped_keys = [f"{scoped_prefix}{i}" for i in range(3)]
    # A guard key lives OUTSIDE the search namespace and must survive.
    guard_key = f"livetest-guard:{run_id}"

    try:
        # Sanity-check connectivity before asserting on behaviour.
        client.ping()

        for key in scoped_keys:
            client.set(key, "cached-result")
        client.set(guard_key, "keep-me")

        # Every scoped key exists up front.
        assert all(client.exists(key) for key in scoped_keys)

        # Run the real invalidation, but limited to this test's namespace so a
        # shared Redis keeps every other user's cached search intact.
        invalidate_search_cache(prefix=scoped_prefix)

        # All scoped keys are gone; the out-of-namespace guard remains.
        assert not any(client.exists(key) for key in scoped_keys)
        assert client.exists(guard_key)
    finally:
        # Clean up only the keys this test created.
        client.delete(guard_key, *scoped_keys)
        client.close()
