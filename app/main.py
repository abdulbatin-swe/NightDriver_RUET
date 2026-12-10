"""FastAPI application entrypoint and lifespan management."""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from app.api.routes import router
from app.config import settings
from app.core.event_processor import EventProcessor
from app.core.session_manager import SessionManager
from app.utils.logging import configure_logging


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging(settings.log_level)
    try:
        yield
    finally:
        await app.state.session_manager.shutdown()


def create_app() -> FastAPI:
    """Create and configure the NIGHT WATCH FastAPI application."""
    application = FastAPI(
        title="NIGHT WATCH",
        description="Real-time fraud detection and natural-language rule engine",
        version="1.0.0",
        lifespan=lifespan,
    )
    session_manager = SessionManager()
    application.state.session_manager = session_manager
    application.state.event_processor = EventProcessor(session_manager=session_manager)
    application.include_router(router)
    return application


app = create_app()
