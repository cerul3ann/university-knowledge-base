"""Locust load test simulating concurrent users running search queries.

The search API requires an authenticated user, so every simulated user obtains a
Bearer token in ``on_start`` and sends it with each request. Credentials are read
from the environment (with local defaults) — no real secrets are hard-coded.

Run against a started stack::

    locust -f load_tests/locustfile.py --host http://localhost:8000

Then open http://localhost:8089 and start a run with 50 users.

A headless run with 50 users for one minute::

    locust -f load_tests/locustfile.py --host http://localhost:8000 \
        --users 50 --spawn-rate 10 --run-time 1m --headless

Environment:
    LOAD_USERNAME  Username for register/login (default: init_loader)
    LOAD_PASSWORD  Password for register/login (default: init-password)
"""

import os
import random

from locust import HttpUser, between, task

QUERIES = [
    "attention",
    "transformer",
    "residual learning",
    "generative adversarial",
    "convolutional network",
    "batch normalization",
    "optimization",
    "object detection",
    "image segmentation",
    "word representations",
]

USERNAME = os.environ.get("LOAD_USERNAME", "init_loader")
PASSWORD = os.environ.get("LOAD_PASSWORD", "init-password")


class SearchUser(HttpUser):
    """A simulated user repeatedly issuing authenticated search requests."""

    wait_time = between(1, 3)

    def on_start(self) -> None:
        """Register (ignoring conflicts) and log in to obtain a Bearer token."""
        credentials = {"username": USERNAME, "password": PASSWORD}
        # A pre-existing load user returns 409; both 201 and 409 are expected.
        with self.client.post(
            "/api/v1/auth/register",
            json=credentials,
            name="/api/v1/auth/register",
            catch_response=True,
        ) as response:
            if response.status_code in (201, 409):
                response.success()
            else:
                response.failure(f"Неожиданный статус регистрации: {response.status_code}")
        with self.client.post(
            "/api/v1/auth/login",
            json=credentials,
            name="/api/v1/auth/login",
            catch_response=True,
        ) as response:
            token = None
            if response.status_code == 200:
                token = response.json().get("access_token")
            if token:
                self.client.headers.update({"Authorization": f"Bearer {token}"})
                response.success()
            else:
                response.failure("Не удалось получить токен доступа")

    @task
    def search(self) -> None:
        """Send a single authenticated search request with a random query."""
        query = random.choice(QUERIES)
        page = random.randint(1, 3)
        self.client.get(
            "/api/v1/search",
            params={"q": query, "page": page, "limit": 10},
            name="/api/v1/search",
        )
