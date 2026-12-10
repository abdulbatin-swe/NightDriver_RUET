"""FastAPI dependency providers for shared application services."""

from fastapi import Request

from app.core.event_processor import EventProcessor


def get_event_processor(request: Request) -> EventProcessor:
    """Retrieve the application-scoped EventProcessor from app.state."""
    return request.app.state.event_processor
