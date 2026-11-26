"""CSV export helpers, including spreadsheet formula-injection protection."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Sequence
from typing import Any

# Characters a spreadsheet may interpret as the start of a formula.
_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def neutralise_csv_cell(value: Any) -> Any:
    """Prevent CSV formula injection.

    String cells that begin with a formula-triggering character are prefixed with a single
    quote so spreadsheet software treats them as text. Non-string values (numbers, dates,
    ``Decimal``) are returned unchanged so numeric columns stay numeric.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        if value.startswith(_DANGEROUS_PREFIXES):
            return "'" + value
        return value
    return value


def build_csv(
    headers: Sequence[str],
    rows: Iterable[Sequence[Any]],
    *,
    metadata: Sequence[tuple[str, str]] = (),
) -> str:
    """Build a CSV document with an optional metadata header block.

    Metadata is written as comment-style lines prefixed with ``#`` so spreadsheet tools
    ignore them but humans (and reviewers) can see provenance and applied filters.
    """
    buffer = io.StringIO()
    for key, value in metadata:
        buffer.write(f"# {neutralise_csv_cell(key)}: {neutralise_csv_cell(value)}\n")

    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow([neutralise_csv_cell(header) for header in headers])
    for row in rows:
        writer.writerow([neutralise_csv_cell(cell) for cell in row])
    return buffer.getvalue()
