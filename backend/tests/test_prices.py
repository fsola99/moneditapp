"""Tests for the price providers and their cache."""

from decimal import Decimal

import httpx
import respx

from app.prices import BTC_URL, DOLAR_URL, SPX_URL, PriceCache

DOLARES = [
    {"casa": "oficial", "nombre": "Oficial", "venta": 1520},
    {"casa": "blue", "nombre": "Blue", "venta": 1545},
    {"casa": "bolsa", "nombre": "Bolsa", "venta": 1500},
]

COINGECKO = {"bitcoin": {"usd": 65276}}

YAHOO = {
    "chart": {
        "result": [
            {
                "meta": {"regularMarketPrice": 5100},
                "indicators": {"quote": [{"close": [5000, 5050, None]}]},
            }
        ]
    }
}


def serve(dolares=DOLARES, btc=COINGECKO, spx=YAHOO):
    """Route every provider to the payloads given, or to a 500 where one is None."""
    for url, payload in ((DOLAR_URL, dolares), (BTC_URL, btc), (SPX_URL, spx)):
        if payload is None:
            respx.get(url).mock(return_value=httpx.Response(500))
        else:
            respx.get(url).mock(return_value=httpx.Response(200, json=payload))


class TestRates:
    @respx.mock
    async def test_the_peso_rate_is_the_configured_quote(self):
        serve()
        result = await PriceCache(dolar_kind="bolsa").rates()
        assert result.ars_per_usd == Decimal("1500")

    @respx.mock
    async def test_a_different_configured_quote_is_used(self):
        serve()
        result = await PriceCache(dolar_kind="blue").rates()
        assert result.ars_per_usd == Decimal("1545")

    @respx.mock
    async def test_one_peso_is_worth_the_reciprocal_of_the_rate(self):
        serve()
        result = await PriceCache(dolar_kind="bolsa").rates()
        assert result.ars == Decimal(1) / Decimal("1500")

    @respx.mock
    async def test_an_unknown_quote_falls_back_to_one_that_exists(self):
        serve()
        result = await PriceCache(dolar_kind="nonesuch").rates()
        assert result.ars_per_usd == Decimal("1520")

    @respx.mock
    async def test_the_bitcoin_price_is_read_from_the_provider(self):
        serve()
        assert (await PriceCache().rates()).btc == Decimal("65276")

    @respx.mock
    async def test_the_index_level_is_the_most_recent_close(self):
        serve()
        assert (await PriceCache().rates()).spx == Decimal("5050")

    @respx.mock
    async def test_the_index_falls_back_to_the_quoted_price_without_closes(self):
        serve(spx={"chart": {"result": [{"meta": {"regularMarketPrice": 5100},
                                         "indicators": {"quote": [{"close": []}]}}]}})
        assert (await PriceCache().rates()).spx == Decimal("5100")

    @respx.mock
    async def test_a_failing_provider_leaves_its_price_unknown(self):
        serve(btc=None)
        assert (await PriceCache().rates()).btc is None

    @respx.mock
    async def test_a_failing_provider_is_named_in_the_errors(self):
        serve(btc=None)
        assert "Bitcoin price unavailable" in (await PriceCache().rates()).source_errors

    @respx.mock
    async def test_a_failing_provider_does_not_stop_the_others(self):
        serve(btc=None)
        assert (await PriceCache().rates()).ars_per_usd == Decimal("1500")

    @respx.mock
    async def test_every_provider_failing_still_returns_rates(self):
        serve(dolares=None, btc=None, spx=None)
        result = await PriceCache().rates()
        assert len(result.source_errors) == 3


class TestCaching:
    @respx.mock
    async def test_a_second_call_within_the_window_makes_no_request(self):
        serve()
        route = respx.get(BTC_URL)
        cache = PriceCache(ttl_seconds=900, now=lambda: 0)
        await cache.rates()
        await cache.rates()
        assert route.call_count == 1

    @respx.mock
    async def test_prices_are_fetched_again_once_the_window_passes(self):
        serve()
        route = respx.get(BTC_URL)
        clock = [0]
        cache = PriceCache(ttl_seconds=900, now=lambda: clock[0])
        await cache.rates()
        clock[0] = 901
        await cache.rates()
        assert route.call_count == 2

    @respx.mock
    async def test_a_forced_refresh_fetches_again_within_the_window(self):
        serve()
        route = respx.get(BTC_URL)
        cache = PriceCache(ttl_seconds=900, now=lambda: 0)
        await cache.rates()
        await cache.rates(force=True)
        assert route.call_count == 2
