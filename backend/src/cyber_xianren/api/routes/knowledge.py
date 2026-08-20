from typing import ClassVar

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field

from cyber_xianren.knowledge.domain.models import (
    MetadataFilter,
    QuerySpec,
    RetrievalMode,
)
from cyber_xianren.knowledge.service import KnowledgeServicePort


class KnowledgeStatusResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    active_sources: int
    active_revisions: int
    active_generation_id: str | None


class KnowledgeIngestResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    run_id: str
    added: int
    changed: int
    reprocessed: int
    deleted: int
    unchanged: int
    failed: int


class MetadataFilterRequest(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    key: str
    value: str | int | float | bool | None


class KnowledgeQueryRequest(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    text: str = Field(min_length=1)
    filters: tuple[MetadataFilterRequest, ...] = ()
    modes: frozenset[RetrievalMode] = frozenset(RetrievalMode)
    entity_hints: tuple[str, ...] = ()
    relation_constraints: tuple[str, ...] = ()
    top_k: int = Field(default=8, ge=1)
    graph_hops: int = Field(default=1, ge=0, le=3)
    explain: bool = False


class KnowledgeQueryResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    candidates: tuple["CandidateResponse", ...]
    citations: tuple["CitationResponse", ...]
    explanation: dict[str, str] | None = None


class CandidateResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    node_id: str
    source_id: str
    revision_id: str
    text: str


class CitationResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    source_id: str
    revision_id: str
    node_id: str
    source_path: str


router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def _service(request: Request) -> KnowledgeServicePort:
    service = getattr(request.app.state, "knowledge_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="knowledge_provider_not_configured",
        )
    return service


@router.get("/status", response_model=KnowledgeStatusResponse)
def get_knowledge_status(request: Request) -> KnowledgeStatusResponse:
    value = _service(request).status()
    return KnowledgeStatusResponse(
        active_sources=value.active_sources,
        active_revisions=value.active_revisions,
        active_generation_id=value.active_generation_id,
    )


@router.post("/ingest", response_model=KnowledgeIngestResponse)
def ingest_knowledge(request: Request) -> KnowledgeIngestResponse:
    value = _service(request).ingest()
    return KnowledgeIngestResponse(
        run_id=value.run_id,
        added=value.added,
        changed=value.changed,
        reprocessed=value.reprocessed,
        deleted=value.deleted,
        unchanged=value.unchanged,
        failed=value.failed,
    )


@router.post("/query", response_model=KnowledgeQueryResponse)
def query_knowledge(
    request: Request, payload: KnowledgeQueryRequest
) -> KnowledgeQueryResponse:
    spec = QuerySpec(
        text=payload.text,
        filters=tuple(MetadataFilter(item.key, item.value) for item in payload.filters),
        modes=payload.modes,
        entity_hints=payload.entity_hints,
        relation_constraints=payload.relation_constraints,
        top_k=payload.top_k,
        graph_hops=payload.graph_hops,
        explain=payload.explain,
    )
    value = _service(request).query(spec)
    return KnowledgeQueryResponse(
        candidates=tuple(
            CandidateResponse(
                node_id=item.node_id,
                source_id=item.source_id,
                revision_id=item.revision_id,
                text=item.text,
            )
            for item in value.candidates
        ),
        citations=tuple(
            CitationResponse(
                source_id=item.source_id,
                revision_id=item.revision_id,
                node_id=item.node_id,
                source_path=item.source_path.as_posix(),
            )
            for item in value.citations
        ),
        explanation={key: str(value) for key, value in value.explanation.items()}
        if value.explanation is not None
        else None,
    )
