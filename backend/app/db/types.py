"""Custom SQLAlchemy column types and helpers.

``MoneyType`` keeps monetary values exact and float-free on both supported engines:

* PostgreSQL → ``NUMERIC(18, 2)`` mapped to ``Decimal``;
* SQLite → stored as an integer number of minor units (cents), converted back to
  ``Decimal`` on read. This avoids SQLite's lossy handling of ``NUMERIC``.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from enum import Enum as PyEnum

from sqlalchemy import Enum as SAEnum
from sqlalchemy import Integer, Numeric
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

TWO_PLACES = Decimal("0.01")
_CENTS = Decimal(100)


class MoneyType(TypeDecorator):
    """Exact decimal money, portable across PostgreSQL and SQLite."""

    impl = Numeric(18, 2)
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect):  # noqa: ANN201
        if dialect.name == "sqlite":
            return dialect.type_descriptor(Integer())
        return dialect.type_descriptor(Numeric(18, 2))

    def process_bind_param(self, value, dialect: Dialect):  # noqa: ANN201
        if value is None:
            return None
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
        if dialect.name == "sqlite":
            return int((amount * _CENTS).to_integral_value(rounding=ROUND_HALF_UP))
        return amount.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    def process_result_value(self, value, dialect: Dialect):  # noqa: ANN201
        if value is None:
            return None
        if dialect.name == "sqlite":
            return (Decimal(int(value)) / _CENTS).quantize(TWO_PLACES)
        return Decimal(value).quantize(TWO_PLACES)


def enum_col(py_enum: type[PyEnum], *, name: str, length: int = 40) -> SAEnum:
    """A portable enum column: VARCHAR + CHECK on both engines, storing member *values*."""
    return SAEnum(
        py_enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        length=length,
        values_callable=lambda enum_cls: [member.value for member in enum_cls],
    )
