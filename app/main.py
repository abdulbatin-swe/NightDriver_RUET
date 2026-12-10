"""FastAPI application entrypoint and lifespan management."""

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from pydantic import TypeAdapter

from app.api.routes import DECIDE_OPENAPI_EXAMPLES, router
from app.config import settings
from app.core.event_processor import EventProcessor
from app.core.session_manager import SessionManager
from app.models.events import DecideEventRequest
from app.utils.logging import configure_logging


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging(settings.log_level)
    try:
        yield
    finally:
        await app.state.session_manager.shutdown()


def _attach_decide_request_schema(application: FastAPI) -> None:
    """Generate accurate OpenAPI requestBody schema for POST /decide from Pydantic models
    without altering raw JSON validation and custom error codes at runtime.
    """

    def custom_openapi() -> dict[str, Any]:
        if application.openapi_schema:
            return application.openapi_schema

        openapi_schema = get_openapi(
            title=application.title,
            version=application.version,
            description=application.description,
            routes=application.routes,
        )

        adapter = TypeAdapter(DecideEventRequest)
        request_schema = adapter.json_schema(ref_template="#/components/schemas/{model}")
        defs = request_schema.pop("$defs", {})

        components = openapi_schema.setdefault("components", {})
        schemas = components.setdefault("schemas", {})
        schemas.update(defs)
        schemas["DecideEventRequest"] = request_schema

        decide_post = openapi_schema.get("paths", {}).get("/decide", {}).get("post")
        if decide_post is not None:
            decide_post["requestBody"] = {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {"$ref": "#/components/schemas/DecideEventRequest"},
                        "examples": DECIDE_OPENAPI_EXAMPLES,
                    }
                },
            }

        application.openapi_schema = openapi_schema
        return application.openapi_schema

    application.openapi = custom_openapi  # type: ignore[method-assign]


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
    _attach_decide_request_schema(application)
    return application


app = create_app()
