"""Pagination helpers shared by repositories and schemas."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 25


@dataclass(slots=True)
class Page:
    """A page of results plus the information the API needs to describe it."""

    items: list[Any]
    total: int
    page: int
    page_size: int

    @property
    def pages(self) -> int:
        if self.page_size <= 0:
            return 0
        return (self.total + self.page_size - 1) // self.page_size

    def to_dict(self, items: list[Any] | None = None) -> dict[str, Any]:
        return {
            "items": self.items if items is None else items,
            "total": self.total,
            "page": self.page,
            "page_size": self.page_size,
            "pages": self.pages,
        }


def normalise(page: int | None, page_size: int | None) -> tuple[int, int]:
    page = max(int(page or 1), 1)
    size = int(page_size or DEFAULT_PAGE_SIZE)
    size = max(1, min(size, MAX_PAGE_SIZE))
    return page, size


def paginate(
    db: Session,
    stmt: Select,
    page: int,
    page_size: int,
    *,
    options: Sequence[Any] = (),
) -> Page:
    """Execute ``stmt`` with limit/offset and return a :class:`Page`.

    ``options`` (e.g. eager-loading) are applied to the row-fetching statement only, never to
    the ``COUNT`` query, so they cannot distort the total.
    """
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int(db.execute(count_stmt).scalar_one() or 0)
    offset = (page - 1) * page_size
    item_stmt = stmt.limit(page_size).offset(offset)
    if options:
        item_stmt = item_stmt.options(*options)
    items = list(db.execute(item_stmt).unique().scalars().all())
    return Page(items=items, total=total, page=page, page_size=page_size)
