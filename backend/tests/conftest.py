"""Shared pytest fixtures and test environment configuration."""

import os

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("TESTING", "true")
os.environ.setdefault("UPLOAD_DIR", os.path.join(os.path.dirname(__file__), "_uploads"))

from app.core.database import Base, get_db  # noqa: E402

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


@pytest.fixture()
def db_session():
    """Provide an isolated in-memory SQLite session for each test.

    :returns: A SQLAlchemy session bound to a fresh in-memory database.
    """
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    """Provide a FastAPI test client wired to the in-memory database.

    :param db_session: The per-test database session fixture.
    :returns: A configured :class:`fastapi.testclient.TestClient`.
    """
    from app.main import app

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def fake_redis(monkeypatch):
    """Patch the search service to use an in-memory Redis replacement.

    :param monkeypatch: Pytest monkeypatch fixture.
    :returns: The fake Redis instance used during the test.
    """
    server = fakeredis.FakeStrictRedis(decode_responses=True)
    monkeypatch.setattr(
        "app.services.search_service.get_redis", lambda: server
    )
    return server


def register_and_login(
    client, username: str = "tester", password: str = "password123"
) -> dict[str, str]:
    """Register a user, log in and return an Authorization header.

    :param client: Test client bound to the in-memory database.
    :param username: Username to create.
    :param password: Password to use.
    :returns: A headers dict carrying the Bearer access token.
    """
    client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password},
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def auth_headers(client):
    """Provide Authorization headers for a default authenticated user.

    :param client: The test client fixture.
    :returns: Headers with a valid Bearer token.
    """
    return register_and_login(client)


def fixture_path(name: str) -> str:
    """Return the absolute path to a named test fixture.

    :param name: Fixture file name.
    :returns: Absolute path inside the fixtures directory.
    """
    return os.path.join(FIXTURES_DIR, name)
