"""Aggregated ``/api/v1`` router.

Sub-routers are added here as they are implemented, keeping ``main.py`` thin. The order is
for readability only — FastAPI matches on path, not registration order.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api import (
    admin,
    audit,
    auth,
    businesses,
    dashboard,
    data_quality,
    datasets,
    flags,
    meta,
    reports,
    transactions,
    users,
)

api_router = APIRouter()

# Authentication and identity.
api_router.include_router(auth.router)
api_router.include_router(meta.router)

# Read-heavy analytics surfaces.
api_router.include_router(dashboard.router)
api_router.include_router(businesses.router)
api_router.include_router(transactions.router)
api_router.include_router(flags.router)
api_router.include_router(flags.queue_router)
api_router.include_router(data_quality.router)

# Dataset administration and reporting.
api_router.include_router(datasets.router)
api_router.include_router(reports.router)
api_router.include_router(audit.router)
api_router.include_router(users.router)
api_router.include_router(admin.router)

__all__ = ["api_router"]
