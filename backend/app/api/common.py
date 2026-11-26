"""Small helpers shared by the API routers (pagination envelopes, CSV responses)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from fastapi import Response

from app.schemas.common import PageMeta, Paginated
from app.utils.csv_safety import build_csv
from app.utils.pagination import Page

# Hard cap on exported rows so an export can never become an unbounded scan.
EXPORT_ROW_LIMIT = 20_000


def page_meta(page: Page) -> PageMeta:
    return PageMeta(page=page.page, page_size=page.page_size, total=page.total, pages=page.pages)


def paginated(page: Page, items: list[Any] | None = None) -> Paginated[Any]:
    """Wrap a repository :class:`Page` in the standard ``{items, meta}`` envelope."""
    return Paginated(items=page.items if items is None else items, meta=page_meta(page))


def csv_response(
    *,
    filename: str,
    headers: Sequence[str],
    rows: Iterable[Sequence[Any]],
    metadata: Sequence[tuple[str, str]] = (),
) -> Response:
    """Return a CSV download with a metadata header block and injection-safe cells."""
    content = build_csv(headers, rows, metadata=metadata)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


def active_filter_summary(filters: Mapping[str, Any]) -> str:
    """A compact, human-readable description of the applied filters (for CSV metadata)."""
    applied = [f"{key}={value}" for key, value in filters.items() if value not in (None, "", False)]
    return ", ".join(applied) if applied else "none"
