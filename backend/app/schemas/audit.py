"""Audit log schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.schemas.common import ORMModel


class AuditLogOut(ORMModel):
    id: int
    actor_user_id: int | None = None
    actor_username: str
    action: str
    target_type: str | None = None
    target_id: str | None = None
    log_metadata: dict[str, Any]
    ip_address: str | None = None
    created_at: datetime
