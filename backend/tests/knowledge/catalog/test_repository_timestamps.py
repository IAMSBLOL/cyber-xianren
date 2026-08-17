from datetime import timedelta
from pathlib import Path

from cyber_xianren.knowledge.catalog.models import (
    IndexGenerationModel,
    IngestionRunModel,
    KnowledgeRevisionModel,
    KnowledgeSourceModel,
)
from cyber_xianren.knowledge.domain.models import GenerationRecord

from .repository_support import (
    CatalogFixture,
    make_revision,
    make_snapshot,
)


def test_catalog_timestamps_reload_as_timezone_aware_utc(
    catalog: CatalogFixture,
) -> None:
    # Given: a committed source, run, revision, and active generation.
    source = catalog.repository.register_source(
        make_snapshot(catalog.database_path.parent / "utc.txt")
    )
    run = catalog.repository.begin_run(change_count=1)
    revision = make_revision(source.source_id, "utc")
    generation = GenerationRecord(
        "generation-utc", Path("indexes/utc"), "manifest-utc", run.run_id
    )
    catalog.repository.activate_revision(
        revision=revision,
        nodes=(),
        entities=(),
        relations=(),
        generation=generation,
    )

    # When: a new session reloads every catalog lifecycle timestamp.
    with catalog.sessions() as session:
        source_model = session.get(KnowledgeSourceModel, source.source_id)
        revision_model = session.get(KnowledgeRevisionModel, revision.revision_id)
        run_model = session.get(IngestionRunModel, run.run_id)
        generation_model = session.get(IndexGenerationModel, generation.generation_id)
        assert source_model is not None
        assert revision_model is not None
        assert revision_model.activated_at is not None
        assert run_model is not None
        assert run_model.finished_at is not None
        assert generation_model is not None
        assert generation_model.activated_at is not None
        timestamps = (
            source_model.created_at,
            source_model.updated_at,
            revision_model.created_at,
            revision_model.activated_at,
            run_model.started_at,
            run_model.finished_at,
            generation_model.created_at,
            generation_model.activated_at,
        )

    # Then: SQLite reloads all public datetimes as aware UTC values.
    assert all(timestamp.tzinfo is not None for timestamp in timestamps)
    assert all(timestamp.utcoffset() == timedelta(0) for timestamp in timestamps)
