"""FastAPI application factory and ASGI entry point."""

from contextlib import asynccontextmanager
from collections.abc import Callable

from fastapi import FastAPI

from cyber_xianren.api.router import api_router
from cyber_xianren.core.config import get_settings
from cyber_xianren.knowledge.service import KnowledgeServicePort


def create_app(
    service_factory: Callable[[], KnowledgeServicePort] | None = None,
) -> FastAPI:
    """Build the FastAPI application from process settings."""
    settings = get_settings()
    service = service_factory() if service_factory is not None else None

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        application.state.knowledge_service = service
        yield

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=lifespan,
    )
    application.include_router(api_router)
    application.state.knowledge_service = service
    return application


app = create_app()
