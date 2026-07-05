def test_openapi_schema_version_is_3_0_3(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["openapi"] == "3.0.3"


def test_swagger_ui_is_available(client):
    response = client.get("/docs")
    assert response.status_code == 200
