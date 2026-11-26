"""Money helpers. Monetary values are always ``Decimal`` — never float."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

TWO_PLACES = Decimal("0.01")


def to_decimal(value: Decimal | int | str | float | None) -> Decimal | None:
    """Coerce a value to a 2-place ``Decimal`` without going through float where avoidable."""
    if value is None:
        return None
    if isinstance(value, Decimal):
        amount = value
    elif isinstance(value, float):
        # Only reached for externally supplied floats; str() keeps the intended value.
        amount = Decimal(str(value))
    else:
        amount = Decimal(value)
    return amount.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def format_money(value: Decimal | int | str | float | None) -> str:
    """Human-readable amount without a currency symbol, e.g. ``1,234,567.89``."""
    amount = to_decimal(value)
    if amount is None:
        return "—"
    return f"{amount:,.2f}"


def format_kes(value: Decimal | int | str | float | None) -> str:
    """Format an amount with the KES label, e.g. ``KES 1,234,567.89``."""
    formatted = format_money(value)
    return "—" if formatted == "—" else f"KES {formatted}"


def percent(numerator: Decimal | float, denominator: Decimal | float, places: int = 1) -> float:
    """Safe percentage; returns 0.0 when the denominator is zero."""
    if not denominator:
        return 0.0
    return round(float(numerator) / float(denominator) * 100.0, places)
