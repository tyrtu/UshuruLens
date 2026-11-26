"""FastAPI application factory and entrypoint."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.router import api_router
from app.core.config import settings
from app.core.constants import DISCLAIMER, NON_AFFILIATION
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging

DESCRIPTION = f"""
Explainable analytics and case-review workflows built on **synthetic revenue data**.

> {DISCLAIMER}

> {NON_AFFILIATION}

UshuruLens is an educational prototype. It is **not** a tax calculator, tax advice product,
taxpayer surveillance system or a replica of any government system, and it processes only
synthetic data generated for demonstration.
"""


def create_app() -> FastAPI:
    configure_logging()

    app = FastAPI(
        title="UshuruLens API",
        version=settings.version,
        description=DESCRIPTION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        contact={"name": "UshuruLens (educational prototype)"},
        license_info={"name": "MIT"},
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,  # Bearer tokens, not cookies
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
