"""FastAPI application factory and ASGI entry point."""

from fastapi import FastAPI

from cyber_xianren.api.router import api_router
from cyber_xianren.core.config import get_settings


def create_app() -> FastAPI:
    """Build the FastAPI application from process settings."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
    )
    application.include_router(api_router)
    return application


app = create_app()
