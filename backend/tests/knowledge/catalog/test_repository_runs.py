from cyber_xianren.knowledge.catalog.models import IngestionRunModel

from .repository_support import CatalogFixture


def test_mark_run_failed_reloads_json_compatible_error(catalog: CatalogFixture) -> None:
    # Given: a running ingestion record and an immutable nested error payload.
    run = catalog.repository.begin_run(change_count=2)
    error = {
        "issues": (
            "parse failed",
            {"retryable": False, "lines": (2, 7)},
        )
    }

    # When: the run is marked failed.
    catalog.repository.mark_run_failed(run.run_id, error)

    # Then: its typed JSON payload and counters survive a database reload.
    with catalog.sessions() as session:
        stored = session.get(IngestionRunModel, run.run_id)
        assert stored is not None
        assert stored.status == "failed"
        assert stored.failed_count == 1
        assert stored.error_json == {
            "issues": ["parse failed", {"retryable": False, "lines": [2, 7]}]
        }
        assert stored.finished_at is not None
