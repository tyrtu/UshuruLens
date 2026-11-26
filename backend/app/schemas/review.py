"""Review workflow schemas (events plus the request bodies for each transition)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.core.enums import ReviewOutcome
from app.schemas.common import EnumStr, ORMModel


class ReviewEventOut(BaseModel):
    id: int
    event_type: EnumStr
    from_status: EnumStr | None = None
    to_status: EnumStr | None = None
    outcome: EnumStr | None = None
    note: str | None = None
    actor_username: str
    actor_user_id: int
    created_at: datetime


class StartReviewRequest(BaseModel):
    note: str | None = Field(default=None, max_length=2000)


class NoteRequest(BaseModel):
    note: str = Field(min_length=1, max_length=2000)


class OutcomeRequest(BaseModel):
    """Record a review outcome without closing the flag."""

    outcome: ReviewOutcome
    note: str = Field(min_length=1, max_length=2000)


class ResolveRequest(BaseModel):
    outcome: ReviewOutcome
    note: str = Field(
        min_length=3,
        max_length=2000,
        description="A reason is required to resolve a flag.",
    )


class DismissRequest(BaseModel):
    note: str = Field(
        min_length=3,
        max_length=2000,
        description="A reason is required to dismiss a flag.",
    )


class ReopenRequest(BaseModel):
    note: str = Field(
        min_length=3,
        max_length=2000,
        description="A reason is required to reopen a flag (admin only).",
    )


class AssignRequest(ORMModel):
    username: str = Field(min_length=1, max_length=60)
