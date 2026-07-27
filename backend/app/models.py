"""The shapes the API accepts and returns."""

import re
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

from .money import Money

MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class AssetKind(StrEnum):
    """How an asset's price is found."""

    ARS = "ars"
    USD = "usd"
    BTC = "btc"
    SPX = "spx"
    MANUAL = "manual"

    @property
    def label(self):
        """Return the name shown for this kind."""
        return {
            AssetKind.ARS: "Argentine pesos",
            AssetKind.USD: "US dollars",
            AssetKind.BTC: "Bitcoin",
            AssetKind.SPX: "S&P 500",
            AssetKind.MANUAL: "Priced by hand",
        }[self]


class Currency(StrEnum):
    """A unit a portfolio can be reported in."""

    USD = "usd"
    ARS = "ars"


def validate_month(value):
    """Return `value` unchanged if it is a YYYY-MM month.

    Raises ValueError otherwise.
    """
    if not MONTH_PATTERN.match(value):
        raise ValueError("month must be YYYY-MM")
    return value


class AssetInput(BaseModel):
    """An asset as it is created or edited."""

    name: str = Field(min_length=1, max_length=80)
    kind: AssetKind
    manual_price_usd: Money | None = Field(default=None, ge=0)

    @field_validator("name")
    @classmethod
    def _strip(cls, value):
        stripped = value.strip()
        if not stripped:
            raise ValueError("name must not be blank")
        return stripped


class Asset(AssetInput):
    """A stored asset."""

    id: int


class EntryInput(BaseModel):
    """What was held of one asset at the end of a month, and what was put in."""

    asset_id: int
    quantity: Money = Field(ge=0)
    contribution_usd: Money = Decimal("0")


class Holding(BaseModel):
    """One asset's position within a valued month."""

    asset_id: int
    name: str
    kind: AssetKind
    quantity: Money
    price: Money
    value: Money
    contribution: Money
    share: Money | None
    change: Money | None
    change_percentage: Money | None
    priced: bool


class Portfolio(BaseModel):
    """A month valued in one currency."""

    month: str
    currency: Currency
    total: Money
    contributions: Money
    previous_total: Money
    gain: Money
    gain_percentage: Money | None
    holdings: list[Holding]
    unpriced: list[str]


class HistoryPoint(BaseModel):
    """One month on the net worth series."""

    month: str
    total: Money
    contributions: Money
    gain: Money
    gain_percentage: Money | None


class Rates(BaseModel):
    """The prices a valuation was built from, per unit in USD."""

    ars: Money | None
    btc: Money | None
    spx: Money | None
    ars_per_usd: Money | None
    source_errors: list[str]
