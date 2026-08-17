"""Environment-backed application configuration."""

from functools import lru_cache
from pathlib import Path
from typing import ClassVar, Final, Self, TypedDict, Unpack

from pydantic import Field, SecretStr, model_validator
from pydantic_core import PydanticCustomError
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic_settings.sources.types import ENV_FILE_SENTINEL, DotenvType

ENV_PREFIX: Final = "CYBER_XIANREN_"
INVALID_CHUNK_OVERLAP: Final = "invalid_chunk_overlap"
INVALID_CHUNK_OVERLAP_MESSAGE: Final = "overlap must be less than chunk_size"


class _SettingsValues(TypedDict, total=False):
    app_name: str
    app_version: str
    debug: bool
    host: str
    port: int
    knowledge_data_dir: Path
    knowledge_source_dirs: tuple[Path, ...]
    knowledge_pipeline_version: str
    knowledge_chunk_size: int
    knowledge_chunk_overlap: int
    knowledge_graph_max_paths_per_chunk: int
    knowledge_retrieval_top_k: int
    knowledge_graph_hops: int
    knowledge_embedding_model: str | None
    knowledge_llm_model: str | None
    knowledge_embedding_api_base: str | None
    knowledge_llm_api_base: str | None
    knowledge_embedding_api_key: SecretStr | str | None
    knowledge_llm_api_key: SecretStr | str | None
    knowledge_embedding_dimensions: int | None
    knowledge_openai_timeout_seconds: float
    knowledge_openai_max_retries: int


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or a local .env file."""

    model_config: ClassVar[SettingsConfigDict] = SettingsConfigDict(
        env_file=".env",
        env_prefix=ENV_PREFIX,
        env_ignore_empty=True,
        extra="ignore",
        frozen=True,
    )

    app_name: str = "Cyber Xianren API"
    app_version: str = "0.1.0"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    knowledge_data_dir: Path = Path("data/knowledge")
    knowledge_source_dirs: tuple[Path, ...] = ()
    knowledge_pipeline_version: str = "1"
    knowledge_chunk_size: int = Field(default=512, ge=64)
    knowledge_chunk_overlap: int = Field(default=64, ge=0)
    knowledge_graph_max_paths_per_chunk: int = Field(default=10, ge=1)
    knowledge_retrieval_top_k: int = Field(default=8, ge=1)
    knowledge_graph_hops: int = Field(default=1, ge=0, le=3)
    knowledge_embedding_model: str | None = None
    knowledge_llm_model: str | None = None
    knowledge_embedding_api_base: str | None = None
    knowledge_llm_api_base: str | None = None
    knowledge_embedding_api_key: SecretStr | None = None
    knowledge_llm_api_key: SecretStr | None = None
    knowledge_embedding_dimensions: int | None = Field(default=None, ge=1)
    knowledge_openai_timeout_seconds: float = Field(default=60.0, gt=0)
    knowledge_openai_max_retries: int = Field(default=3, ge=0, le=10)

    def __init__(
        self,
        *,
        _env_file: DotenvType | None = ENV_FILE_SENTINEL,
        **values: Unpack[_SettingsValues],
    ) -> None:
        """Initialize settings with an optional environment-file override."""
        super().__init__(_env_file=_env_file, **values)

    @model_validator(mode="after")
    def validate_overlap(self) -> Self:
        """Reject a node overlap that leaves no unique node content."""
        if self.knowledge_chunk_overlap >= self.knowledge_chunk_size:
            raise PydanticCustomError(
                INVALID_CHUNK_OVERLAP,
                INVALID_CHUNK_OVERLAP_MESSAGE,
            )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide immutable settings instance."""
    return Settings()
