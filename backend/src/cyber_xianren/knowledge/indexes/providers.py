from dataclasses import dataclass, field
from typing import Final

from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.core.embeddings import MockEmbedding
from llama_index.core.extractors import (
    KeywordExtractor,
    QuestionsAnsweredExtractor,
    SummaryExtractor,
    TitleExtractor,
)
from llama_index.core.indices.property_graph import (
    ImplicitPathExtractor,
    SimpleLLMPathExtractor,
)
from llama_index.core.llms import LLM, MockLLM
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.llms.openai import OpenAI
from typing_extensions import override

from cyber_xianren.core.config import Settings
from cyber_xianren.knowledge.domain.identity import build_pipeline_fingerprint

_TEST_BASE: Final = "mock://offline"
_TEST_EMBED_MODEL: Final = "mock-embedding"
_TEST_LLM_MODEL: Final = "mock-llm"
_PARSER_VERSION: Final = "canonical-readers:1"
_EXTRACTOR_VERSION: Final = "semantic-metadata:1"
_PROMPT_VERSION: Final = "property-graph:1"


@dataclass(frozen=True, slots=True)
class KnowledgeProviderConfigurationError(ValueError):
    missing_fields: tuple[str, ...]

    @override
    def __str__(self) -> str:
        return "missing knowledge provider settings: " + ", ".join(self.missing_fields)


@dataclass(frozen=True, slots=True)
class KnowledgeProviders:
    embed_model: BaseEmbedding = field(repr=False)
    llm: LLM = field(repr=False)
    embedding_fingerprint: str
    pipeline_fingerprint: str


def _fingerprints(
    *,
    pipeline_version: str,
    chunk_size: int,
    chunk_overlap: int,
    embedding_model: str,
    embedding_api_base: str,
    embedding_dimensions: int | None,
    llm_model: str,
    llm_api_base: str,
) -> tuple[str, str]:
    embedding = build_pipeline_fingerprint(
        pipeline_version="embedding:1",
        parser="none",
        chunk_size=1,
        chunk_overlap=0,
        embedding_model=embedding_model,
        embedding_api_base=embedding_api_base,
        embedding_dimensions=embedding_dimensions,
        llm_model="none",
        llm_api_base="none",
        extractor="none",
    )
    pipeline = build_pipeline_fingerprint(
        pipeline_version=pipeline_version,
        parser=_PARSER_VERSION,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        embedding_model=embedding_model,
        embedding_api_base=embedding_api_base,
        embedding_dimensions=embedding_dimensions,
        llm_model=llm_model,
        llm_api_base=llm_api_base,
        extractor=f"{_EXTRACTOR_VERSION}:{_PROMPT_VERSION}",
    )
    return embedding, pipeline


def build_test_providers(embed_dim: int = 8) -> KnowledgeProviders:
    embedding, pipeline = _fingerprints(
        pipeline_version="test:1",
        chunk_size=64,
        chunk_overlap=0,
        embedding_model=_TEST_EMBED_MODEL,
        embedding_api_base=_TEST_BASE,
        embedding_dimensions=embed_dim,
        llm_model=_TEST_LLM_MODEL,
        llm_api_base=_TEST_BASE,
    )
    return KnowledgeProviders(
        embed_model=MockEmbedding(embed_dim=embed_dim, model_name=_TEST_EMBED_MODEL),
        llm=MockLLM(),
        embedding_fingerprint=embedding,
        pipeline_fingerprint=pipeline,
    )


def build_knowledge_providers(settings: Settings) -> KnowledgeProviders:
    configured = (
        ("knowledge_embedding_model", settings.knowledge_embedding_model),
        ("knowledge_embedding_api_base", settings.knowledge_embedding_api_base),
        ("knowledge_embedding_api_key", settings.knowledge_embedding_api_key),
        ("knowledge_llm_model", settings.knowledge_llm_model),
        ("knowledge_llm_api_base", settings.knowledge_llm_api_base),
        ("knowledge_llm_api_key", settings.knowledge_llm_api_key),
    )
    missing = tuple(name for name, value in configured if value is None)
    if missing:
        raise KnowledgeProviderConfigurationError(missing)
    embedding_model = settings.knowledge_embedding_model
    embedding_base = settings.knowledge_embedding_api_base
    embedding_key = settings.knowledge_embedding_api_key
    llm_model = settings.knowledge_llm_model
    llm_base = settings.knowledge_llm_api_base
    llm_key = settings.knowledge_llm_api_key
    assert embedding_model is not None
    assert embedding_base is not None
    assert embedding_key is not None
    assert llm_model is not None
    assert llm_base is not None
    assert llm_key is not None
    embedding, pipeline = _fingerprints(
        pipeline_version=settings.knowledge_pipeline_version,
        chunk_size=settings.knowledge_chunk_size,
        chunk_overlap=settings.knowledge_chunk_overlap,
        embedding_model=embedding_model,
        embedding_api_base=embedding_base,
        embedding_dimensions=settings.knowledge_embedding_dimensions,
        llm_model=llm_model,
        llm_api_base=llm_base,
    )
    return KnowledgeProviders(
        embed_model=OpenAIEmbedding(
            model_name=embedding_model,
            api_base=embedding_base,
            api_key=embedding_key.get_secret_value(),
            dimensions=settings.knowledge_embedding_dimensions,
            timeout=settings.knowledge_openai_timeout_seconds,
            max_retries=settings.knowledge_openai_max_retries,
        ),
        llm=OpenAI(
            model=llm_model,
            api_base=llm_base,
            api_key=llm_key.get_secret_value(),
            timeout=settings.knowledge_openai_timeout_seconds,
            max_retries=settings.knowledge_openai_max_retries,
        ),
        embedding_fingerprint=embedding,
        pipeline_fingerprint=pipeline,
    )


def build_metadata_extractors(
    llm: LLM,
) -> tuple[TitleExtractor, SummaryExtractor, QuestionsAnsweredExtractor, KeywordExtractor]:
    return (
        TitleExtractor(llm=llm, show_progress=False),
        SummaryExtractor(llm=llm, show_progress=False),
        QuestionsAnsweredExtractor(llm=llm, show_progress=False),
        KeywordExtractor(llm=llm, show_progress=False),
    )


def build_graph_extractors(
    llm: LLM, max_paths_per_chunk: int
) -> tuple[ImplicitPathExtractor, SimpleLLMPathExtractor]:
    return (
        ImplicitPathExtractor(),
        SimpleLLMPathExtractor(
            llm=llm,
            max_paths_per_chunk=max_paths_per_chunk,
            num_workers=1,
        ),
    )
