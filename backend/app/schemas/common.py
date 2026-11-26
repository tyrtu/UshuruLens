"""Shared schema primitives: money serialisation, pagination envelope, common models."""

from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Annotated, Any, Generic, TypeVar

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer

_TWO_PLACES = Decimal("0.01")


def _money_str(value: Decimal) -> str:
    """Money is serialised as a fixed 2-decimal **string** to avoid float rounding."""
    return f"{Decimal(value).quantize(_TWO_PLACES):.2f}"


def _opt_money_str(value: Decimal | None) -> str | None:
    return None if value is None else _money_str(value)


def _enum_to_value(value: Any) -> Any:
    """Coerce ``StrEnum`` members (and plain enums) to their underlying value."""
    return value.value if isinstance(value, Enum) else value


# Use these for every monetary field in a response schema.
Money = Annotated[Decimal, PlainSerializer(_money_str, return_type=str)]
OptMoney = Annotated[Decimal | None, PlainSerializer(_opt_money_str, return_type=str | None)]
# Use this for columns mapped to enums so the API always returns the plain string value.
EnumStr = Annotated[str, BeforeValidator(_enum_to_value)]

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PageMeta(BaseModel):
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total: int = Field(ge=0)
    pages: int = Field(ge=0)


class Paginated(BaseModel, Generic[T]):
    """Consistent pagination envelope used by every list endpoint."""

    items: list[T]
    meta: PageMeta


class CountItem(BaseModel):
    key: str
    label: str
    count: int = Field(ge=0)
    value: OptMoney = None


class MessageResponse(BaseModel):
    message: str


class NoticeOut(BaseModel):
    disclaimer: str
    non_affiliation: str
