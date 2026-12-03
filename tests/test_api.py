from fastapi.testclient import TestClient

from evalgate_api.app import create_app


def test_api_health() -> None:
    client = TestClient(create_app())
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["service"] == "evalgate-api"
