from unittest.mock import MagicMock, patch

from tests.conftest import register_and_login


def _register(client, username: str, password: str = "password123"):
    return client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password},
    )


def _es_hit(owner_id: str) -> dict:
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
    response = _register(client, "alice")
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "alice"
    assert "id" in body
    assert "password_hash" not in body
    assert "password" not in body


def test_register_duplicate_username_conflict(client):
    _register(client, "bob")
    response = _register(client, "bob")
    assert response.status_code == 409
    assert "error" in response.json()


def test_register_invalid_username_returns_422(client):
    response = _register(client, "ab")
    assert response.status_code == 422
    message = response.json()["error"]["message"]
    assert "Имя пользователя" in message


def test_register_short_password_returns_422(client):
    response = _register(client, "shorty", password="short")
    assert response.status_code == 422
    message = response.json()["error"]["message"]
    assert "Пароль" in message


def test_register_password_over_72_ascii_bytes_rejected(client):
    response = _register(client, "long_ascii", password="a" * 73)
    assert response.status_code == 422
    message = response.json()["error"]["message"]
    assert "72" in message


def test_register_password_over_72_multibyte_bytes_rejected(client):
    # 37 Cyrillic letters are 74 UTF-8 bytes, so the byte limit rejects it.
    response = _register(client, "long_cyr", password="я" * 37)
    assert response.status_code == 422
    assert "72" in response.json()["error"]["message"]


def test_register_password_exactly_72_ascii_bytes_accepted(client):
    password = "a" * 72
    assert _register(client, "edge_72", password=password).status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "edge_72", "password": password},
    )
    assert login.status_code == 200


def test_change_password_over_72_bytes_rejected(client):
    headers = register_and_login(client, "chg_long")
    response = client.patch(
        "/api/v1/auth/password",
        json={"current_password": "password123", "new_password": "a" * 73},
        headers=headers,
    )
    assert response.status_code == 422
    assert "72" in response.json()["error"]["message"]


def test_login_with_72_byte_prefix_plus_extra_char_fails(client):
    # Without a guard bcrypt would truncate to 72 bytes and match the hash.
    password = "a" * 72
    assert _register(client, "prefix_72", password=password).status_code == 201
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "prefix_72", "password": password + "b"},
    )
    assert response.status_code == 401


def test_change_username_current_password_over_72_bytes_returns_401(client):
    headers = register_and_login(client, "cur_long_name")
    response = client.patch(
        "/api/v1/auth/username",
        json={"new_username": "cur_long_name2", "current_password": "a" * 73},
        headers=headers,
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_current_password"


def test_change_password_current_password_over_72_bytes_returns_401(client):
    headers = register_and_login(client, "cur_long_pass")
    response = client.patch(
        "/api/v1/auth/password",
        json={"current_password": "a" * 73, "new_password": "new-password456"},
        headers=headers,
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_current_password"


def test_login_success_returns_token(client):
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
    headers = register_and_login(client, "erin")
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["username"] == "erin"


def test_protected_endpoint_without_token_returns_401(client):
    response = client.get("/api/v1/documents")
    assert response.status_code == 401
    assert "error" in response.json()


def test_user_document_not_visible_to_other_user(client, auth_headers):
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
    assert client.get("/api/v1/documents", headers=headers_a).json() != []


def test_search_is_scoped_to_current_user(client, fake_redis):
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
    schema = client.get("/openapi.json").json()
    schemes = schema["components"]["securitySchemes"]
    bearer = [
        scheme
        for scheme in schemes.values()
        if scheme.get("type") == "http" and scheme.get("scheme") == "bearer"
    ]
    assert bearer


def _login_headers(client, username: str, password: str) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_me_returns_display_name_field(client):
    headers = register_and_login(client, "disp_none")
    body = client.get("/api/v1/auth/me", headers=headers).json()
    assert "display_name" in body
    assert body["display_name"] is None


def test_update_display_name_sets_value(client):
    headers = register_and_login(client, "disp_set")
    response = client.patch(
        "/api/v1/auth/profile",
        json={"display_name": "  Расул Садулаев  "},
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["display_name"] == "Расул Садулаев"
    assert body["username"] == "disp_set"
    assert "password_hash" not in body
    me = client.get("/api/v1/auth/me", headers=headers).json()
    assert me["display_name"] == "Расул Садулаев"


def test_update_display_name_empty_clears_it(client):
    headers = register_and_login(client, "disp_clear")
    client.patch(
        "/api/v1/auth/profile",
        json={"display_name": "Временное"},
        headers=headers,
    )
    response = client.patch(
        "/api/v1/auth/profile",
        json={"display_name": "   "},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["display_name"] is None


def test_update_display_name_too_long_rejected(client):
    headers = register_and_login(client, "disp_long")
    response = client.patch(
        "/api/v1/auth/profile",
        json={"display_name": "я" * 61},
        headers=headers,
    )
    assert response.status_code == 422
    assert "Отображаемое имя" in response.json()["error"]["message"]


def test_update_profile_requires_authentication(client):
    response = client.patch(
        "/api/v1/auth/profile", json={"display_name": "x"}
    )
    assert response.status_code == 401


def test_display_name_change_is_isolated_per_user(client):
    headers_a = register_and_login(client, "iso_a")
    headers_b = register_and_login(client, "iso_b")
    client.patch(
        "/api/v1/auth/profile",
        json={"display_name": "Только А"},
        headers=headers_a,
    )
    me_b = client.get("/api/v1/auth/me", headers=headers_b).json()
    assert me_b["display_name"] is None
    assert me_b["username"] == "iso_b"


def test_change_username_success(client):
    headers = register_and_login(client, "name_old")
    response = client.patch(
        "/api/v1/auth/username",
        json={"new_username": "name_new", "current_password": "password123"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["username"] == "name_new"


def test_change_username_old_login_fails_new_login_works(client):
    headers = register_and_login(client, "switch_old")
    client.patch(
        "/api/v1/auth/username",
        json={"new_username": "switch_new", "current_password": "password123"},
        headers=headers,
    )
    old = client.post(
        "/api/v1/auth/login",
        json={"username": "switch_old", "password": "password123"},
    )
    assert old.status_code == 401
    new = client.post(
        "/api/v1/auth/login",
        json={"username": "switch_new", "password": "password123"},
    )
    assert new.status_code == 200
    assert new.json()["user"]["username"] == "switch_new"


def test_change_username_taken_returns_409(client):
    register_and_login(client, "taken_target")
    headers = register_and_login(client, "taken_source")
    response = client.patch(
        "/api/v1/auth/username",
        json={
            "new_username": "taken_target",
            "current_password": "password123",
        },
        headers=headers,
    )
    assert response.status_code == 409


def test_change_username_wrong_password_returns_401(client):
    headers = register_and_login(client, "name_guard")
    response = client.patch(
        "/api/v1/auth/username",
        json={"new_username": "name_guard2", "current_password": "wrong-pass"},
        headers=headers,
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_current_password"
    assert (
        client.get("/api/v1/auth/me", headers=headers).json()["username"]
        == "name_guard"
    )


def test_change_username_same_as_current_rejected(client):
    headers = register_and_login(client, "same_name")
    response = client.patch(
        "/api/v1/auth/username",
        json={"new_username": "same_name", "current_password": "password123"},
        headers=headers,
    )
    assert response.status_code == 422


def test_change_password_success(client):
    headers = register_and_login(client, "pass_ok")
    response = client.patch(
        "/api/v1/auth/password",
        json={
            "current_password": "password123",
            "new_password": "new-password456",
        },
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert "password" not in body
    assert "password_hash" not in body
    assert "access_token" not in body
    assert "token_version" not in body


def test_change_password_old_password_fails_new_works(client):
    register_and_login(client, "pass_switch")
    headers = _login_headers(client, "pass_switch", "password123")
    client.patch(
        "/api/v1/auth/password",
        json={
            "current_password": "password123",
            "new_password": "brand-new-pass",
        },
        headers=headers,
    )
    old = client.post(
        "/api/v1/auth/login",
        json={"username": "pass_switch", "password": "password123"},
    )
    assert old.status_code == 401
    new = client.post(
        "/api/v1/auth/login",
        json={"username": "pass_switch", "password": "brand-new-pass"},
    )
    assert new.status_code == 200


def test_change_password_wrong_current_returns_401(client):
    headers = register_and_login(client, "pass_guard")
    response = client.patch(
        "/api/v1/auth/password",
        json={
            "current_password": "not-the-password",
            "new_password": "another-pass",
        },
        headers=headers,
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_current_password"


def test_change_password_same_as_old_rejected(client):
    headers = register_and_login(client, "pass_same")
    response = client.patch(
        "/api/v1/auth/password",
        json={
            "current_password": "password123",
            "new_password": "password123",
        },
        headers=headers,
    )
    assert response.status_code == 422


def test_old_token_revoked_after_password_change(client):
    old_headers = register_and_login(client, "revoke_me")
    assert client.get("/api/v1/auth/me", headers=old_headers).status_code == 200

    client.patch(
        "/api/v1/auth/password",
        json={
            "current_password": "password123",
            "new_password": "fresh-password-1",
        },
        headers=old_headers,
    )

    revoked = client.get("/api/v1/auth/me", headers=old_headers)
    assert revoked.status_code == 401
    assert revoked.json()["error"]["code"] == "invalid_token"

    new_headers = _login_headers(client, "revoke_me", "fresh-password-1")
    assert client.get("/api/v1/auth/me", headers=new_headers).status_code == 200


def test_missing_token_returns_invalid_token_code(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


def test_malformed_token_returns_invalid_token_code(client):
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-real-jwt"},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


def test_change_password_requires_authentication(client):
    response = client.patch(
        "/api/v1/auth/password",
        json={"current_password": "a", "new_password": "b"},
    )
    assert response.status_code == 401


def _fixture() -> str:
    from tests.conftest import fixture_path

    return fixture_path("sample.pdf")
