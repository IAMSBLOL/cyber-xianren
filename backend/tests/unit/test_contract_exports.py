from __future__ import annotations

from importlib import import_module
from importlib.util import find_spec
from typing import Final

REQUIRED_EXPORTS: Final = frozenset(
    {
        "AgentEvent",
        "AgentRunRequest",
        "AgentRuntime",
        "AppError",
        "ArtifactStorage",
        "CheckpointFactory",
        "DocumentStorage",
        "EventRepository",
        "Evidence",
        "IngestionResult",
        "KnowledgeSearchRequest",
        "KnowledgeService",
        "TaskRepository",
    }
)


def test_contract_package_exports_the_frozen_public_surface() -> None:
    # Given: the architecture requires a versioned contracts package.
    package_name = "cyber_xianren.contracts"

    # When: the package and its public names are inspected.
    package_spec = find_spec(package_name)

    # Then: every required cross-module contract is importable from one surface.
    assert package_spec is not None
    exported_names = frozenset(dir(import_module(package_name)))
    assert exported_names >= REQUIRED_EXPORTS
