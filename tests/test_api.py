from fastapi.testclient import TestClient

from smarttutor_queue.app import app, queue

client = TestClient(app)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_task_api():
    response = client.post(
        "/tasks",
        json={"task_type": "generate_test", "payload": {"questions": 5}, "idempotency_key": "api-test-key"},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["task"]["task_type"] == "generate_test"
    assert data["duplicate"] is False


def test_metrics_api():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "queue_length" in response.json()
