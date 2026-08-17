"""Stable SHA-256 identities for knowledge-domain records."""

import hashlib
import json
from collections.abc import Mapping
from typing import Final

from cyber_xianren.knowledge.domain.models import JsonValue

SHA256_HEX_LENGTH: Final = 64


def _digest(parts: Mapping[str, JsonValue]) -> str:
    encoded = json.dumps(
        parts,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_pipeline_fingerprint(  # noqa: PLR0913
    *,
    pipeline_version: str,
    parser: str,
    chunk_size: int,
    chunk_overlap: int,
    embedding_model: str,
    embedding_api_base: str,
    embedding_dimensions: int | None,
    llm_model: str,
    llm_api_base: str,
    extractor: str,
) -> str:
    """Hash every pipeline input that can affect produced knowledge records."""
    return _digest(
        {
            "chunk_overlap": chunk_overlap,
            "chunk_size": chunk_size,
            "embedding_api_base": embedding_api_base,
            "embedding_dimensions": embedding_dimensions,
            "embedding_model": embedding_model,
            "extractor": extractor,
            "llm_api_base": llm_api_base,
            "llm_model": llm_model,
            "parser": parser,
            "pipeline_version": pipeline_version,
        }
    )


def build_revision_id(
    source_id: str,
    content_hash: str,
    pipeline_fingerprint: str,
) -> str:
    """Hash the source content and pipeline identity into a revision identity."""
    return _digest(
        {
            "content_hash": content_hash,
            "pipeline_fingerprint": pipeline_fingerprint,
            "source_id": source_id,
        }
    )


def build_node_id(
    revision_id: str,
    ordinal: int,
    text_hash: str,
    locator_key: str,
) -> str:
    """Hash revision-local node coordinates into a stable node identity."""
    return _digest(
        {
            "locator_key": locator_key,
            "ordinal": ordinal,
            "revision_id": revision_id,
            "text_hash": text_hash,
        }
    )
