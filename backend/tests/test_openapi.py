"""Tests for the OpenAPI schema version and Swagger UI availability."""


def test_openapi_schema_version_is_3_0_3(client):
    """The generated schema declares OpenAPI 3.0.3 as required by the task."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["openapi"] == "3.0.3"


def test_swagger_ui_is_available(client):
    """Swagger UI is served at /docs."""
    response = client.get("/docs")
    assert response.status_code == 200
