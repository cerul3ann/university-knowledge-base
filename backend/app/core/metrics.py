"""Prometheus metrics for the search endpoint."""

from prometheus_client import Counter, Histogram

SEARCH_REQUESTS = Counter(
    "search_requests_total",
    "Total number of search requests served.",
)

SEARCH_ERRORS = Counter(
    "search_errors_total",
    "Total number of failed search requests.",
)

SEARCH_LATENCY = Histogram(
    "search_request_duration_seconds",
    "Latency of the search endpoint in seconds.",
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)
