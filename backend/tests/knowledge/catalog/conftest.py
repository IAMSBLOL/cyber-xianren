# ruff: noqa: INP001

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from cyber_xianren.knowledge.catalog.database import create_catalog_engine
from cyber_xianren.knowledge.catalog.repository import CatalogRepository


@dataclass(frozen=True, slots=True)
class CatalogFixture:
    database_path: Path
    engine: Engine
    sessions: sessionmaker[Session]
    repository: CatalogRepository


@pytest.fixture
def catalog(tmp_path: Path) -> Iterator[CatalogFixture]:
    # Given: a unique database path configured for the real Alembic migration.
    database_path = tmp_path / "catalog.sqlite"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path.as_posix()}")

    # When: the catalog schema is migrated to head.
    command.upgrade(config, "head")
    engine = create_catalog_engine(database_path)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    # Then: repository tests receive isolated, migrated catalog resources.
    yield CatalogFixture(
        database_path=database_path,
        engine=engine,
        sessions=sessions,
        repository=CatalogRepository(sessions),
    )
    engine.dispose()
