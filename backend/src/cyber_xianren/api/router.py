"""Top-level API router."""

from fastapi import APIRouter

from cyber_xianren.api.routes.health import router as health_router
from cyber_xianren.api.routes.knowledge import router as knowledge_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(knowledge_router)
