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
    wait_time = between(1, 3)

    def on_start(self) -> None:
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
        query = random.choice(QUERIES)
        page = random.randint(1, 3)
        self.client.get(
            "/api/v1/search",
            params={"q": query, "page": page, "limit": 10},
            name="/api/v1/search",
        )
