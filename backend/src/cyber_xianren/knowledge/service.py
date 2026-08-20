from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from cyber_xianren.knowledge.domain.models import (
    IngestionSummary,
    KnowledgeStatus,
    QueryResult,
    QuerySpec,
)


class KnowledgeQueryPlannerPort(Protocol):
    def query(self, spec: QuerySpec) -> QueryResult: ...


class KnowledgeServicePort(Protocol):
    def ingest(self) -> IngestionSummary: ...

    def query(self, spec: QuerySpec) -> QueryResult: ...

    def status(self) -> KnowledgeStatus: ...


@dataclass(frozen=True, slots=True)
class KnowledgeBaseService:
    ingest_workflow: Callable[[], IngestionSummary]
    query_planner: KnowledgeQueryPlannerPort
    status_value: KnowledgeStatus

    def ingest(self) -> IngestionSummary:
        return self.ingest_workflow()

    def query(self, spec: QuerySpec) -> QueryResult:
        return self.query_planner.query(spec)

    def status(self) -> KnowledgeStatus:
        return self.status_value
