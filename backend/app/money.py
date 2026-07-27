"""Exact decimal arithmetic and the serialised money type used across the API."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Annotated

from pydantic import PlainSerializer

CENTS = Decimal("0.01")
UNITS = Decimal("0.00000001")

def plain(value):
    """Return `value` written out in full, never in scientific notation.

    `str(Decimal("0.00000001"))` gives `1E-8`, which is the same number but not a form
    anyone wants to read in a table or store in a column.
    """
    return format(Decimal(value), "f")


# Money crosses the API as a string. Serialising through float would round values that
# Decimal kept exact, which is the one thing this application must not do.
Money = Annotated[Decimal, PlainSerializer(plain, return_type=str, when_used="json")]


def decimal(value, default=None):
    """Return `value` as a Decimal, or `default` if it does not represent a number.

    Floats are converted through their string form, so 0.1 stays 0.1 rather than
    becoming the binary value nearest to it.
    """
    if value is None or value == "":
        return default
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return default


def as_money(value):
    """Return `value` rounded to two decimal places, half away from zero."""
    return Decimal(value).quantize(CENTS, rounding=ROUND_HALF_UP)


def as_units(value):
    """Return `value` rounded to eight decimal places, enough for a satoshi."""
    return Decimal(value).quantize(UNITS, rounding=ROUND_HALF_UP)


def percentage(part, whole):
    """Return `part` of `whole` as a percentage, or None when `whole` is zero.

    A zero denominator has no meaningful percentage, and returning None says so rather
    than implying a change of nothing.
    """
    if not whole:
        return None
    return as_money(part / whole * 100)
