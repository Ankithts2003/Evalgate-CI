from fastapi.testclient import TestClient

from evalgate_demo.app import create_app


def test_weak_prompt_keeps_retrieval_and_drops_the_answer(monkeypatch) -> None:
    monkeypatch.setenv("EVALGATE_DEMO_DEGRADE", "weak-prompt")
    with TestClient(create_app()) as client:
        response = client.post(
            "/query",
            json={"question": "What is the annual home office stipend?"},
        )

    body = response.json()
    assert response.status_code == 200
    assert body["answer"] == "Please refer to the employee handbook for details."
    assert body["contexts"]
    assert body["prompt_version"] == "weak-prompt-v1"
    assert "remote-work-policy" in body["sources"]


def test_top_k_3_returns_at_most_three_contexts(monkeypatch) -> None:
    monkeypatch.setenv("EVALGATE_DEMO_DEGRADE", "top-k-3")
    with TestClient(create_app()) as client:
        response = client.post(
            "/query",
            json={"question": "What is the annual home office stipend?", "top_k": 5},
        )

    body = response.json()
    assert response.status_code == 200
    assert len(body["contexts"]) <= 3
    assert body["metadata"]["top_k"] == 3
