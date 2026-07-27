"""Fetches what a unit of each asset kind is worth in US dollars."""

import asyncio
import time
from decimal import Decimal

import httpx

from .models import Rates
from .money import decimal

DOLAR_URL = "https://dolarapi.com/v1/dolares"
BTC_URL = "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd"
SPX_URL = "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?range=5d&interval=1d"

# The rate at which savings can actually be moved between pesos and dollars, which is
# the one that makes a peso balance comparable to a dollar balance.
DEFAULT_DOLAR = "bolsa"

USER_AGENT = "moneditapp (https://github.com/fsola99/moneditapp)"


class PriceCache:
    """Serves prices from the providers, reusing a recent answer where there is one."""

    def __init__(self, ttl_seconds=900, dolar_kind=DEFAULT_DOLAR, now=time.monotonic):
        self._ttl = ttl_seconds
        self._dolar_kind = dolar_kind
        self._now = now
        self._rates = None
        self._fetched_at = None
        self._lock = asyncio.Lock()

    async def rates(self, force=False):
        """Return the current rates, fetching them when the cached ones have aged out.

        Only one fetch runs at a time however many callers arrive together.
        """
        async with self._lock:
            if not force and self._fresh():
                return self._rates
            self._rates = await self._fetch()
            self._fetched_at = self._now()
            return self._rates

    def _fresh(self):
        return (
            self._rates is not None
            and self._fetched_at is not None
            and self._now() - self._fetched_at < self._ttl
        )

    async def _fetch(self):
        """Return freshly fetched rates, naming whichever sources failed."""
        async with httpx.AsyncClient(
            timeout=20, headers={"User-Agent": USER_AGENT}, follow_redirects=True
        ) as client:
            ars_per_usd, btc, spx = await asyncio.gather(
                _ars_per_usd(client, self._dolar_kind),
                _btc_usd(client),
                _spx_usd(client),
            )

        errors = []
        if ars_per_usd is None:
            errors.append("Argentine peso rate unavailable")
        if btc is None:
            errors.append("Bitcoin price unavailable")
        if spx is None:
            errors.append("S&P 500 price unavailable")

        return Rates(
            # One peso is worth one dollar divided by the rate.
            ars=(Decimal(1) / ars_per_usd) if ars_per_usd else None,
            btc=btc,
            spx=spx,
            ars_per_usd=ars_per_usd,
            source_errors=errors,
        )


async def _json(client, url):
    """Return the JSON body at `url`, or None if the request does not succeed."""
    try:
        response = await client.get(url)
        if response.status_code == 200:
            return response.json()
    except (httpx.HTTPError, ValueError):
        return None
    return None


async def _ars_per_usd(client, kind):
    """Return how many pesos buy a dollar, or None when the rate is unavailable.

    Falls back to any other quoted rate if the requested one is absent, so an unusual
    `kind` degrades to a usable number rather than to nothing.
    """
    payload = await _json(client, DOLAR_URL)
    if not isinstance(payload, list) or not payload:
        return None

    quotes = {
        str(item.get("casa", "")).lower(): decimal(item.get("venta"))
        for item in payload
        if isinstance(item, dict)
    }
    chosen = quotes.get(kind.lower())
    if chosen:
        return chosen
    return next((value for value in quotes.values() if value), None)


async def _btc_usd(client):
    """Return the price of one bitcoin in dollars, or None when it is unavailable."""
    payload = await _json(client, BTC_URL)
    if not isinstance(payload, dict):
        return None
    return decimal(payload.get("bitcoin", {}).get("usd"))


async def _spx_usd(client):
    """Return the S&P 500 level, or None when it is unavailable.

    Reads the most recent close, falling back to the quote carried in the metadata.
    """
    payload = await _json(client, SPX_URL)
    if not isinstance(payload, dict):
        return None

    results = payload.get("chart", {}).get("result") or []
    if not results:
        return None

    meta = results[0].get("meta", {})
    quotes = (results[0].get("indicators", {}).get("quote") or [{}])[0]
    closes = [decimal(value) for value in (quotes.get("close") or []) if value is not None]

    if closes:
        return closes[-1]
    return decimal(meta.get("regularMarketPrice"))
