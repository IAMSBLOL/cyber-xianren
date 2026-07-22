from http import HTTPStatus

from fastapi.testclient import TestClient

from cyber_xianren.main import create_app


def test_health_endpoint_reports_service_readiness() -> None:
    # Given: the FastAPI application is created from the public factory.
    client = TestClient(create_app())

    # When: a caller checks the versioned health endpoint.
    response = client.get("/api/v1/health")

    # Then: the service reports a stable readiness contract.
    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"status": "ok"}
