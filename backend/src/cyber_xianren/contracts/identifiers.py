"""Semantic identifiers shared across application boundaries."""

from typing import NewType

AgentRunId = NewType("AgentRunId", str)
ArtifactId = NewType("ArtifactId", str)
CheckpointThreadId = NewType("CheckpointThreadId", str)
DocumentId = NewType("DocumentId", str)
EventId = NewType("EventId", str)
EventSequence = NewType("EventSequence", int)
GenerationId = NewType("GenerationId", str)
KnowledgeBaseId = NewType("KnowledgeBaseId", str)
TaskId = NewType("TaskId", str)
WorkerId = NewType("WorkerId", str)
