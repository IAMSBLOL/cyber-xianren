"""Service health endpoint."""

from typing import ClassVar, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Stable readiness response."""

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    status: Literal["ok"] = "OK"


router = APIRouter(prefix="/health", tags=["system"])


@router.get("", summary="Check service readiness")
def get_health() -> HealthResponse:
    """Report that the API process is ready to serve requests."""
    return HealthResponse(status="ok")
