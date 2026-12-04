from fastapi.testclient import TestClient

from evalgate_api.app import create_app


def test_api_health() -> None:
    client = TestClient(create_app())
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["service"] == "evalgate-api"


def test_api_calibration_example() -> None:
    client = TestClient(create_app())
    response = client.post("/v1/calibrations", json={"labels_path": "calibration/judge-calibration.example.yaml"})

    assert response.status_code == 200
    body = response.json()
    assert body["n_labels"] == 6
    assert body["score_agreements"]
