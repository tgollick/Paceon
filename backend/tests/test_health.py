import pytest
from fastapi.testclient import TestClient


@pytest.mark.integration
def test_health_check(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}
