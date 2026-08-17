# ruff: noqa: INP001

from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from cyber_xianren.core.config import Settings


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


def test_knowledge_settings_reject_overlap_equal_to_chunk_size() -> None:
    # Given: a chunk overlap with no unique content remaining.
    # When: settings are created with overlap equal to chunk size.
    with pytest.raises(ValidationError):
        _ = Settings(
            _env_file=None,
            knowledge_chunk_size=64,
            knowledge_chunk_overlap=64,
        )

    # Then: the invalid chunking configuration is rejected.


def test_knowledge_settings_redact_embedding_api_key() -> None:
    # Given: an embedding API key supplied through configuration.
    # When: settings are created.
    settings = Settings(
        _env_file=None,
        knowledge_embedding_api_key="redaction-test-value",
    )

    # Then: the key is typed and rendered without exposing its value.
    embedding_api_key = settings.knowledge_embedding_api_key
    assert isinstance(embedding_api_key, SecretStr)
    assert str(embedding_api_key) == "**********"
    assert embedding_api_key.get_secret_value() == "redaction-test-value"
