from http import HTTPStatus
from pathlib import Path

from fastapi.testclient import TestClient

from cyber_xianren.knowledge.domain.models import (
    Citation,
    IngestionSummary,
    KnowledgeStatus,
    QueryResult,
    RetrievalCandidate,
    RetrievalMode,
)
from cyber_xianren.main import create_app


class FakeService:
    def status(self) -> KnowledgeStatus:
        return KnowledgeStatus(1, 1, "generation-1")

    def ingest(self) -> IngestionSummary:
        return IngestionSummary("run-1", 1, 0, 0, 0, 0, 0)

    def query(self, spec: object) -> QueryResult:
        candidate = RetrievalCandidate(
            "node-1", "source-1", "revision-1", "text", {"line_start": 1}, {RetrievalMode.VECTOR: 1.0}
        )
        citation = Citation("source-1", "revision-1", "node-1", Path("fixture.txt"), {"line_start": 1})
        return QueryResult((candidate,), (citation,), None)


def test_knowledge_routes_use_service_contract() -> None:
    client = TestClient(create_app(lambda: FakeService()))

    assert client.get("/api/v1/knowledge/status").json() == {
        "active_sources": 1,
        "active_revisions": 1,
        "active_generation_id": "generation-1",
    }
    assert client.post("/api/v1/knowledge/ingest").status_code == HTTPStatus.OK
    response = client.post(
        "/api/v1/knowledge/query",
        json={"text": "find", "modes": ["vector"]},
    )
    assert response.status_code == HTTPStatus.OK
    assert response.json()["citations"][0]["node_id"] == "node-1"


def test_knowledge_routes_report_missing_service_as_503() -> None:
    response = TestClient(create_app()).get("/api/v1/knowledge/status")

    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert response.json()["detail"] == "knowledge_provider_not_configured"
