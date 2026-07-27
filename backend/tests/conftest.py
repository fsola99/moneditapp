"""Shared fixtures. The database path is set before the app is imported."""

import os
import tempfile
from decimal import Decimal

import pytest

os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "import.db")

from app.models import Rates  # noqa: E402
from app.storage import Store  # noqa: E402


def rates(ars="0.00065", btc="65000", spx="5000", ars_per_usd="1538.46", errors=()):
    """Return a Rates with the values given, so a test states only what it cares about."""
    return Rates(
        ars=Decimal(ars) if ars is not None else None,
        btc=Decimal(btc) if btc is not None else None,
        spx=Decimal(spx) if spx is not None else None,
        ars_per_usd=Decimal(ars_per_usd) if ars_per_usd is not None else None,
        source_errors=list(errors),
    )


@pytest.fixture
def store(tmp_path):
    """Return a store backed by a database of its own."""
    created = Store(str(tmp_path / "test.db"))
    yield created
    created.close()


class StubPrices:
    """Serves fixed rates in place of the live providers."""

    def __init__(self, served=None):
        self.served = served or rates()
        self.calls = 0

    async def rates(self, force=False):
        self.calls += 1
        return self.served
