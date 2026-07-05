"""Tests for authentication, authorization and per-user data isolation."""

from unittest.mock import MagicMock, patch

from tests.conftest import register_and_login


def _register(client, username: str, password: str = "password123"):
    """Register a user through the API.

    :param client: Test client.
    :param username: Username to create.
    :param password: Password to use.
    :returns: The HTTP response.
    """
    return client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password},
    )


def _es_hit(owner_id: str) -> dict:
    """Build a fake Elasticsearch hit owned by a user.

    :param owner_id: Owner id stored on the chunk.
    :returns: A hit dictionary.
    """
    return {
        "_score": 1.2,
        "_source": {
            "chunk_id": "doc-1_0",
            "file_name": "notes.pdf",
            "page_number": 1,
            "text": "Текст фрагмента",
            "document_id": "doc-1",
            "owner_id": owner_id,
        },
    }


def test_register_success(client):
    """Registration returns 201 with safe user data and no password hash."""
    response = _register(client, "alice")
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "alice"
    assert "id" in body
    assert "password_hash" not in body
    assert "password" not in body


def test_register_duplicate_username_conflict(client):
    """Registering an existing username returns HTTP 409."""
    _register(client, "bob")
    response = _register(client, "bob")
    assert response.status_code == 409
    assert "error" in response.json()


def test_register_invalid_username_returns_422(client):
    """A too-short username is rejected with 422 and a clear message."""
    response = _register(client, "ab")
    assert response.status_code == 422
    message = response.json()["error"]["message"]
    assert "Имя пользователя" in message


def test_register_short_password_returns_422(client):
    """A password shorter than eight characters is rejected with 422."""
    response = _register(client, "shorty", password="short")
    assert response.status_code == 422
    message = response.json()["error"]["message"]
    assert "Пароль" in message


def test_login_success_returns_token(client):
    """A valid login returns a bearer token and minimal user identity."""
    _register(client, "carol")
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "carol", "password": "password123"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["username"] == "carol"


def test_login_wrong_password_returns_401(client):
    """A wrong password is rejected with a neutral 401 message."""
    _register(client, "dave")
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "dave", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json()["error"]["message"] == (
        "Неверное имя пользователя или пароль"
    )


def test_me_returns_current_user(client):
    """The /me endpoint returns the authenticated user's data."""
    headers = register_and_login(client, "erin")
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["username"] == "erin"


def test_protected_endpoint_without_token_returns_401(client):
    """A protected endpoint rejects requests that carry no token."""
    response = client.get("/api/v1/documents")
    assert response.status_code == 401
    assert "error" in response.json()


def test_user_document_not_visible_to_other_user(client, auth_headers):
    """A document created by one user is invisible to another user."""
    headers_a = register_and_login(client, "user_a")
    headers_b = register_and_login(client, "user_b")

    with patch(
        "app.services.document_service.index_chunks", return_value=1
    ), patch("app.services.document_service.invalidate_search_cache"):
        with open(_fixture(), "rb") as handle:
            client.post(
                "/api/v1/documents/upload",
                files={"file": ("sample.pdf", handle, "application/pdf")},
                headers=headers_a,
            )

    assert client.get("/api/v1/documents", headers=headers_a).json() != []
    assert client.get("/api/v1/documents", headers=headers_b).json() == []


def test_user_cannot_delete_other_users_document(client):
    """One user deleting another user's document gets a 404, not a deletion."""
    headers_a = register_and_login(client, "owner_user")
    headers_b = register_and_login(client, "intruder_user")

    with patch(
        "app.services.document_service.index_chunks", return_value=1
    ), patch("app.services.document_service.invalidate_search_cache"):
        with open(_fixture(), "rb") as handle:
            upload = client.post(
                "/api/v1/documents/upload",
                files={"file": ("sample.pdf", handle, "application/pdf")},
                headers=headers_a,
            )
    document_id = upload.json()["id"]

    with patch("app.services.document_service.delete_document_chunks"), patch(
        "app.services.document_service.invalidate_search_cache"
    ):
        response = client.delete(
            f"/api/v1/documents/{document_id}", headers=headers_b
        )
    assert response.status_code == 404
    # The document still exists for its real owner.
    assert client.get("/api/v1/documents", headers=headers_a).json() != []


def test_search_is_scoped_to_current_user(client, fake_redis):
    """The Elasticsearch query filters by the current user's owner id."""
    headers_a = register_and_login(client, "search_a")
    headers_b = register_and_login(client, "search_b")
    id_a = client.get("/api/v1/auth/me", headers=headers_a).json()["id"]
    id_b = client.get("/api/v1/auth/me", headers=headers_b).json()["id"]

    es = MagicMock()
    es.search.return_value = {"hits": {"total": {"value": 0}, "hits": []}}
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ):
        client.get("/api/v1/search", params={"q": "поиск"}, headers=headers_b)

    body = es.search.call_args.kwargs["body"]
    owner_filter = body["query"]["bool"]["filter"]["term"]["owner_id"]
    assert owner_filter == id_b
    assert owner_filter != id_a


def test_search_history_is_isolated_per_user(client, fake_redis):
    """Each user only sees their own search history."""
    headers_a = register_and_login(client, "hist_a")
    headers_b = register_and_login(client, "hist_b")

    es = MagicMock()
    es.search.return_value = {"hits": {"total": {"value": 0}, "hits": []}}
    with patch("app.services.search_service.ensure_index"), patch(
        "app.services.search_service.get_es", return_value=es
    ):
        client.get("/api/v1/search", params={"q": "альфа"}, headers=headers_a)
        client.get("/api/v1/search", params={"q": "бета"}, headers=headers_b)

    history_a = client.get("/api/v1/search/history", headers=headers_a).json()
    history_b = client.get("/api/v1/search/history", headers=headers_b).json()
    assert [item["query"] for item in history_a] == ["альфа"]
    assert [item["query"] for item in history_b] == ["бета"]


def test_openapi_contains_bearer_security_scheme(client):
    """The OpenAPI schema exposes an HTTP bearer security scheme."""
    schema = client.get("/openapi.json").json()
    schemes = schema["components"]["securitySchemes"]
    bearer = [
        scheme
        for scheme in schemes.values()
        if scheme.get("type") == "http" and scheme.get("scheme") == "bearer"
    ]
    assert bearer


def _fixture() -> str:
    """Return the path to the shared sample PDF fixture.

    :returns: Absolute path to ``sample.pdf``.
    """
    from tests.conftest import fixture_path

    return fixture_path("sample.pdf")
