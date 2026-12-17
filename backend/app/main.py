"""FastAPI app factory."""

from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from app.api.v1 import health
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.request_context import RequestIdMiddleware
from app.schemas.problem import ProblemDetails


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="DocVault API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestIdMiddleware)
    register_error_handlers(app)
    # Health endpoints are unversioned and unauthenticated; everything else lives under /api/v1.
    app.include_router(health.router)
    app.include_router(api_router, prefix="/api/v1")
    app.openapi = lambda: _openapi(app)  # type: ignore[method-assign]
    return app


def _openapi(app: FastAPI) -> dict[str, Any]:
    """The OpenAPI schema (the frontend client is generated from it), with the error body added."""
    if app.openapi_schema is None:
        schema = get_openapi(
            title=app.title, version=app.version, routes=app.routes, description=app.description
        )
        error_schema = ProblemDetails.model_json_schema(ref_template="#/components/schemas/{model}")
        schema.setdefault("components", {}).setdefault("schemas", {})["ProblemDetails"] = (
            error_schema
        )
        app.openapi_schema = schema
    return app.openapi_schema


app = create_app()
