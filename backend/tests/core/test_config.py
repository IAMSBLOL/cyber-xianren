# ruff: noqa: INP001

from collections.abc import Callable
from pathlib import Path
from typing import Final

import pytest
from pydantic import ValidationError

from cyber_xianren.core.config import Settings

_SETTINGS_FACTORIES: Final[tuple[Callable[[str], Settings], ...]] = (
    lambda value: Settings(_env_file=None, knowledge_embedding_api_key=value),
    lambda value: Settings(_env_file=None, knowledge_llm_api_key=value),
)


def test_knowledge_settings_have_safe_local_defaults() -> None:
    # Given: no environment-file overrides.
    # When: settings are created for local development.
    settings = Settings(_env_file=None)

    # Then: knowledge processing is disabled by safe, local defaults.
    assert settings.knowledge_data_dir == Path("data/knowledge")
    assert settings.knowledge_source_dirs == ()
    assert settings.knowledge_pipeline_version == "1"
    assert settings.knowledge_chunk_size == 512
    assert settings.knowledge_chunk_overlap == 64
    assert settings.knowledge_embedding_model is None
    assert settings.knowledge_llm_model is None
    assert settings.knowledge_embedding_api_base is None
    assert settings.knowledge_llm_api_base is None
    assert settings.knowledge_embedding_api_key is None
    assert settings.knowledge_llm_api_key is None


def test_knowledge_settings_use_configured_env_file_by_default(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Given: a configured local environment file.
    env_file = tmp_path / ".env"
    _ = env_file.write_text(
        "CYBER_XIANREN_KNOWLEDGE_CHUNK_SIZE=128\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    # When: settings are created without an environment-file override.
    settings = Settings()

    # Then: the configured environment file contributes its setting.
    assert settings.knowledge_chunk_size == 128


def test_knowledge_settings_load_complete_example() -> None:
    # Given: the complete checked-in environment example.
    env_file = Path(__file__).resolve().parents[2] / ".env.example"

    # When: settings load the example file.
    settings = Settings(_env_file=env_file)

    # Then: empty optional values remain absent after parsing.
    assert settings.knowledge_embedding_model is None
    assert settings.knowledge_llm_model is None
    assert settings.knowledge_embedding_api_key is None
    assert settings.knowledge_llm_api_key is None
    assert settings.knowledge_embedding_dimensions is None


@pytest.mark.parametrize(("chunk_size", "chunk_overlap"), [(64, 64), (64, 65)])
def test_knowledge_settings_reject_overlap_at_or_above_chunk_size(
    chunk_size: int,
    chunk_overlap: int,
) -> None:
    # Given: a chunk overlap with no unique content remaining.
    # When: settings are created with overlap at or above chunk size.
    with pytest.raises(ValidationError):
        _ = Settings(
            _env_file=None,
            knowledge_chunk_size=chunk_size,
            knowledge_chunk_overlap=chunk_overlap,
        )

    # Then: the invalid chunking configuration is rejected.


@pytest.mark.parametrize(
    "settings_factory",
    _SETTINGS_FACTORIES,
    ids=["embedding", "llm"],
)
def test_knowledge_settings_redact_api_keys(
    settings_factory: Callable[[str], Settings],
) -> None:
    # Given: an API key supplied through configuration.
    sentinel = "fake-test-api-key"

    # When: settings are created.
    settings = settings_factory(sentinel)

    # Then: renderable configuration representations do not expose it.
    assert sentinel not in str(settings)
    assert sentinel not in repr(settings)
    assert sentinel not in settings.model_dump_json()
