"""Integration tests that require real external services.

These tests are opt-in and skipped during the default unit-test run. Each module
documents the environment variable that enables it (for example
``RUN_LIVE_REDIS_TESTS=true``) and the service it needs.
"""
