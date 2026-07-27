"""SQLite persistence for assets and monthly entries."""

import sqlite3
from decimal import Decimal

from .models import Asset, AssetKind, Rates
from .money import decimal, plain

SCHEMA = """
CREATE TABLE IF NOT EXISTS assets (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT    NOT NULL,
    kind              TEXT    NOT NULL,
    manual_price_usd  TEXT
);

CREATE TABLE IF NOT EXISTS entries (
    month             TEXT    NOT NULL,
    asset_id          INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    quantity          TEXT    NOT NULL,
    contribution_usd  TEXT    NOT NULL DEFAULT '0',
    PRIMARY KEY (month, asset_id)
);

CREATE INDEX IF NOT EXISTS entries_by_month ON entries(month);

-- The prices a month was valued at, captured when it is saved. Without them every
-- month would be valued at today's prices and no price movement could ever show up
-- as a gain.
CREATE TABLE IF NOT EXISTS month_rates (
    month         TEXT PRIMARY KEY,
    ars           TEXT,
    btc           TEXT,
    spx           TEXT,
    ars_per_usd   TEXT
);
"""


class Store:
    """Holds assets and the monthly entries recorded against them."""

    def __init__(self, path):
        self._connection = sqlite3.connect(path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.executescript(SCHEMA)
        self._connection.commit()

    def close(self):
        """Release the underlying connection."""
        self._connection.close()

    # -- assets ---------------------------------------------------------------

    def assets(self):
        """Return every asset, ordered by name."""
        rows = self._connection.execute(
            "SELECT id, name, kind, manual_price_usd FROM assets ORDER BY name COLLATE NOCASE"
        ).fetchall()
        return [self._asset(row) for row in rows]

    def asset(self, asset_id):
        """Return one asset, or None when no asset has that id."""
        row = self._connection.execute(
            "SELECT id, name, kind, manual_price_usd FROM assets WHERE id = ?", (asset_id,)
        ).fetchone()
        return self._asset(row) if row else None

    def add_asset(self, data):
        """Store a new asset and return it with the id it was given."""
        price = None if data.manual_price_usd is None else plain(data.manual_price_usd)
        cursor = self._connection.execute(
            "INSERT INTO assets (name, kind, manual_price_usd) VALUES (?, ?, ?)",
            (data.name, data.kind.value, price),
        )
        self._connection.commit()
        return self.asset(cursor.lastrowid)

    def update_asset(self, asset_id, data):
        """Replace an asset's details and return it, or None when it does not exist."""
        price = None if data.manual_price_usd is None else plain(data.manual_price_usd)
        cursor = self._connection.execute(
            "UPDATE assets SET name = ?, kind = ?, manual_price_usd = ? WHERE id = ?",
            (data.name, data.kind.value, price, asset_id),
        )
        self._connection.commit()
        return self.asset(asset_id) if cursor.rowcount else None

    def delete_asset(self, asset_id):
        """Remove an asset and every entry recorded against it.

        Returns whether an asset was removed.
        """
        cursor = self._connection.execute("DELETE FROM assets WHERE id = ?", (asset_id,))
        self._connection.commit()
        return cursor.rowcount > 0

    # -- entries --------------------------------------------------------------

    def months(self):
        """Return every month that has entries, oldest first."""
        rows = self._connection.execute(
            "SELECT DISTINCT month FROM entries ORDER BY month"
        ).fetchall()
        return [row["month"] for row in rows]

    def entries(self, month):
        """Return the entries recorded for `month`, keyed by asset id."""
        rows = self._connection.execute(
            "SELECT asset_id, quantity, contribution_usd FROM entries WHERE month = ?",
            (month,),
        ).fetchall()
        return {
            row["asset_id"]: (
                decimal(row["quantity"], Decimal("0")),
                decimal(row["contribution_usd"], Decimal("0")),
            )
            for row in rows
        }

    def save_entries(self, month, entries):
        """Replace the entries for `month` with `entries`.

        Replacing rather than merging means removing a row in the interface removes it
        here too. Entries naming an unknown asset are left out.
        """
        known = {asset.id for asset in self.assets()}
        rows = [
            (month, entry.asset_id, plain(entry.quantity), plain(entry.contribution_usd))
            for entry in entries
            if entry.asset_id in known
        ]

        with self._connection:
            self._connection.execute("DELETE FROM entries WHERE month = ?", (month,))
            self._connection.executemany(
                "INSERT INTO entries (month, asset_id, quantity, contribution_usd) "
                "VALUES (?, ?, ?, ?)",
                rows,
            )
        return len(rows)

    # -- rates ----------------------------------------------------------------

    def save_rates(self, month, rates):
        """Record the prices `month` was valued at, replacing any already held."""
        self._connection.execute(
            "INSERT INTO month_rates (month, ars, btc, spx, ars_per_usd) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(month) DO UPDATE SET "
            "ars = excluded.ars, btc = excluded.btc, spx = excluded.spx, "
            "ars_per_usd = excluded.ars_per_usd",
            (
                month,
                _text(rates.ars),
                _text(rates.btc),
                _text(rates.spx),
                _text(rates.ars_per_usd),
            ),
        )
        self._connection.commit()

    def rates(self, month):
        """Return the prices recorded for `month`, or None if none were recorded."""
        row = self._connection.execute(
            "SELECT ars, btc, spx, ars_per_usd FROM month_rates WHERE month = ?", (month,)
        ).fetchone()
        if row is None:
            return None
        return Rates(
            ars=decimal(row["ars"]),
            btc=decimal(row["btc"]),
            spx=decimal(row["spx"]),
            ars_per_usd=decimal(row["ars_per_usd"]),
            source_errors=[],
        )

    def delete_month(self, month):
        """Remove every entry for `month` and report whether any were removed."""
        with self._connection:
            cursor = self._connection.execute("DELETE FROM entries WHERE month = ?", (month,))
            self._connection.execute("DELETE FROM month_rates WHERE month = ?", (month,))
        return cursor.rowcount > 0

    @staticmethod
    def _asset(row):
        return Asset(
            id=row["id"],
            name=row["name"],
            kind=AssetKind(row["kind"]),
            manual_price_usd=decimal(row["manual_price_usd"]),
        )


def _text(value):
    """Return `value` as a string for storage, or None when it is absent."""
    return None if value is None else plain(value)
