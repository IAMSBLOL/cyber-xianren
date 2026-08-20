from cyber_xianren.knowledge.domain.models import IngestionSummary, KnowledgeStatus
from cyber_xianren.knowledge.service import KnowledgeBaseService


def test_service_exposes_application_contracts() -> None:
    expected = IngestionSummary("run-1", 1, 0, 0, 0, 0, 0)
    service = KnowledgeBaseService(
        lambda: expected,
        object(),
        KnowledgeStatus(1, 1, "generation-1"),
    )

    assert service.ingest() == expected
    assert service.status().active_sources == 1
