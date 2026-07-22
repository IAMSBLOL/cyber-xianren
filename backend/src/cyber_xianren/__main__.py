"""Runnable module entry point for the Cyber Xianren API."""

import uvicorn

from cyber_xianren.core.config import get_settings


def main() -> None:
    """Run the FastAPI development server."""
    settings = get_settings()
    uvicorn.run(
        "cyber_xianren.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )


if __name__ == "__main__":
    main()
