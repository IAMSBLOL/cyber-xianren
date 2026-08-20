from dataclasses import FrozenInstanceError

import pytest
from llama_index.core import Settings as LlamaSettings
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
from llama_index.core.llms import MockLLM
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.llms.openai import OpenAI

from cyber_xianren.core.config import Settings
from cyber_xianren.knowledge.indexes.providers import (
    KnowledgeProviderConfigurationError,
    build_graph_extractors,
    build_knowledge_providers,
    build_metadata_extractors,
    build_test_providers,
)


def configured_settings(**overrides: str) -> Settings:
    values = {
        "knowledge_embedding_model": "embed-model",
        "knowledge_embedding_api_base": "https://embed.example/v1",
        "knowledge_embedding_api_key": "embed-secret",
        "knowledge_llm_model": "chat-model",
        "knowledge_llm_api_base": "https://chat.example/v1",
        "knowledge_llm_api_key": "chat-secret",
        "knowledge_embedding_dimensions": 12,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_build_test_providers_returns_frozen_deterministic_bundle() -> None:
    providers = build_test_providers(embed_dim=12)

    assert isinstance(providers.embed_model, MockEmbedding)
    assert isinstance(providers.llm, MockLLM)
    assert providers.embed_model.get_text_embedding("same") == providers.embed_model.get_text_embedding("same")
    with pytest.raises(FrozenInstanceError):
        providers.embedding_fingerprint = "changed"


def test_missing_production_settings_are_reported_together_without_secrets() -> None:
    settings = Settings(_env_file=None, knowledge_embedding_api_key="secret-value")

    with pytest.raises(KnowledgeProviderConfigurationError) as caught:
        build_knowledge_providers(settings)

    assert caught.value.missing_fields == (
        "knowledge_embedding_model",
        "knowledge_embedding_api_base",
        "knowledge_llm_model",
        "knowledge_llm_api_base",
        "knowledge_llm_api_key",
    )
    assert "secret-value" not in str(caught.value)


def test_production_providers_use_independent_relay_configuration() -> None:
    previous_embed = LlamaSettings._embed_model
    previous_llm = LlamaSettings._llm

    providers = build_knowledge_providers(configured_settings())

    assert isinstance(providers.embed_model, OpenAIEmbedding)
    assert providers.embed_model.model_name == "embed-model"
    assert providers.embed_model.api_base == "https://embed.example/v1"
    assert providers.embed_model.dimensions == 12
    assert isinstance(providers.llm, OpenAI)
    assert providers.llm.model == "chat-model"
    assert providers.llm.api_base == "https://chat.example/v1"
    assert LlamaSettings._embed_model is previous_embed
    assert LlamaSettings._llm is previous_llm


def test_fingerprints_change_for_public_pipeline_inputs_but_not_keys() -> None:
    initial = build_knowledge_providers(configured_settings())
    key_change = build_knowledge_providers(
        configured_settings(
            knowledge_embedding_api_key="new-embed-secret",
            knowledge_llm_api_key="new-chat-secret",
        )
    )
    model_change = build_knowledge_providers(
        configured_settings(knowledge_llm_model="other-chat")
    )

    assert initial.embedding_fingerprint == key_change.embedding_fingerprint
    assert initial.pipeline_fingerprint == key_change.pipeline_fingerprint
    assert initial.pipeline_fingerprint != model_change.pipeline_fingerprint
    assert "secret" not in repr(initial)


def test_extractor_factories_use_injected_llm_and_bound_graph_paths() -> None:
    llm = MockLLM()

    metadata = build_metadata_extractors(llm)
    graph = build_graph_extractors(llm, max_paths_per_chunk=7)

    assert [type(item) for item in metadata] == [
        TitleExtractor,
        SummaryExtractor,
        QuestionsAnsweredExtractor,
        KeywordExtractor,
    ]
    assert all(item.llm is llm for item in metadata)
    assert isinstance(graph[0], ImplicitPathExtractor)
    assert isinstance(graph[1], SimpleLLMPathExtractor)
    assert graph[1].llm is llm
    assert graph[1].max_paths_per_chunk == 7
