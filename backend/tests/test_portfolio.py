"""Tests for the valuation of a month."""

from decimal import Decimal

from app.models import Asset, AssetKind, Currency
from app.portfolio import history, to_currency, unit_price_usd, value_month

from .conftest import rates

USD = Asset(id=1, name="Dollars", kind=AssetKind.USD, manual_price_usd=None)
BTC = Asset(id=2, name="Bitcoin", kind=AssetKind.BTC, manual_price_usd=None)
ARS = Asset(id=3, name="Pesos", kind=AssetKind.ARS, manual_price_usd=None)
SPX = Asset(id=4, name="S&P 500", kind=AssetKind.SPX, manual_price_usd=None)
FLAT = Asset(id=5, name="Apartment", kind=AssetKind.MANUAL, manual_price_usd=Decimal("90000"))

ASSETS = [USD, BTC, ARS, SPX, FLAT]


def entry(quantity, contribution="0"):
    return (Decimal(quantity), Decimal(contribution))


def value(month="2026-02", entries=None, previous=None, now=None, before=None,
          currency=Currency.USD, assets=ASSETS):
    return value_month(
        month=month,
        assets=assets,
        entries=entries or {},
        previous_entries=previous or {},
        rates=now or rates(),
        previous_rates=before or rates(),
        currency=currency,
    )


class TestUnitPriceUsd:
    def test_a_dollar_is_worth_one_dollar(self):
        assert unit_price_usd(USD, rates()) == Decimal(1)

    def test_bitcoin_is_worth_the_quoted_price(self):
        assert unit_price_usd(BTC, rates(btc="70000")) == Decimal("70000")

    def test_a_hand_priced_asset_is_worth_the_price_recorded_against_it(self):
        assert unit_price_usd(FLAT, rates()) == Decimal("90000")

    def test_an_unavailable_quote_leaves_the_price_unknown(self):
        assert unit_price_usd(BTC, rates(btc=None)) is None


class TestToCurrency:
    def test_dollars_are_returned_unchanged(self):
        assert to_currency(Decimal("100"), Currency.USD, rates()) == Decimal("100")

    def test_pesos_are_the_dollar_amount_at_the_quoted_rate(self):
        converted = to_currency(Decimal("100"), Currency.ARS, rates(ars_per_usd="1500"))
        assert converted == Decimal("150000")

    def test_an_unavailable_rate_leaves_the_amount_in_dollars(self):
        converted = to_currency(Decimal("100"), Currency.ARS, rates(ars_per_usd=None))
        assert converted == Decimal("100")


class TestValueMonth:
    def test_the_total_is_every_holding_valued_at_its_price(self):
        result = value(entries={1: entry("500"), 2: entry("0.1")})
        assert result.total == Decimal("7000.00")

    def test_the_first_recorded_month_reports_no_gain(self):
        result = value(entries={1: entry("1000", "1000")})
        assert result.gain == Decimal("0.00")

    def test_the_first_recorded_month_has_no_gain_percentage(self):
        result = value(entries={1: entry("1000", "1000")})
        assert result.gain_percentage is None

    def test_money_paid_in_is_not_counted_as_a_gain(self):
        result = value(
            entries={1: entry("1500", "500")},
            previous={1: entry("1000")},
        )
        assert result.gain == Decimal("0.00")

    def test_a_rise_in_price_is_counted_as_a_gain(self):
        result = value(
            entries={2: entry("1")},
            previous={2: entry("1")},
            now=rates(btc="70000"),
            before=rates(btc="65000"),
        )
        assert result.gain == Decimal("5000.00")

    def test_a_fall_in_price_is_counted_as_a_loss(self):
        result = value(
            entries={2: entry("1")},
            previous={2: entry("1")},
            now=rates(btc="60000"),
            before=rates(btc="65000"),
        )
        assert result.gain == Decimal("-5000.00")

    def test_a_gain_alongside_a_contribution_reports_only_the_gain(self):
        result = value(
            entries={1: entry("1000", "1000"), 2: entry("1")},
            previous={2: entry("1")},
            now=rates(btc="66000"),
            before=rates(btc="65000"),
        )
        assert result.gain == Decimal("1000.00")

    def test_money_that_appears_without_being_recorded_counts_as_a_gain(self):
        # The only honest reading: an unexplained increase is either a gain or a
        # contribution that was not entered, and the app cannot invent the latter.
        result = value(entries={1: entry("1500")}, previous={1: entry("1000")})
        assert result.gain == Decimal("500.00")

    def test_the_gain_percentage_is_measured_against_what_was_invested(self):
        # Started with 1000, added 1000, ended with 2200: 200 on 2000 is 10%.
        result = value(
            entries={1: entry("2200", "1000")},
            previous={1: entry("1000")},
        )
        assert result.gain_percentage == Decimal("10.00")

    def test_contributions_are_totalled_across_holdings(self):
        result = value(
            entries={1: entry("100", "60"), 2: entry("1", "40")},
            previous={1: entry("100")},
        )
        assert result.contributions == Decimal("100.00")

    def test_the_previous_total_is_valued_at_the_earlier_months_prices(self):
        result = value(
            entries={2: entry("1")},
            previous={2: entry("1")},
            now=rates(btc="70000"),
            before=rates(btc="65000"),
        )
        assert result.previous_total == Decimal("65000.00")

    def test_each_holding_reports_its_share_of_the_total(self):
        result = value(entries={1: entry("7500"), 2: entry("0.5")})
        shares = {holding.name: holding.share for holding in result.holdings}
        assert shares["Dollars"] == Decimal("18.75")

    def test_holdings_are_ordered_with_the_largest_first(self):
        result = value(entries={1: entry("100"), 2: entry("1"), 3: entry("1000000")})
        assert [holding.name for holding in result.holdings][0] == "Bitcoin"

    def test_an_asset_without_a_price_is_named_as_unpriced(self):
        result = value(entries={2: entry("1")}, now=rates(btc=None))
        assert result.unpriced == ["Bitcoin"]

    def test_an_asset_without_a_price_contributes_nothing_to_the_total(self):
        result = value(entries={1: entry("500"), 2: entry("1")}, now=rates(btc=None))
        assert result.total == Decimal("500.00")

    def test_an_entry_for_an_unknown_asset_is_left_out(self):
        result = value(entries={1: entry("100"), 999: entry("5")})
        assert result.total == Decimal("100.00")

    def test_a_month_with_no_entries_is_worth_nothing(self):
        assert value(entries={}).total == Decimal("0.00")

    def test_pesos_are_valued_through_the_dollar_rate(self):
        result = value(entries={3: entry("1000000")}, now=rates(ars="0.001"))
        assert result.total == Decimal("1000.00")

    def test_a_portfolio_can_be_reported_in_pesos(self):
        result = value(
            entries={1: entry("100")},
            now=rates(ars_per_usd="1500"),
            currency=Currency.ARS,
        )
        assert result.total == Decimal("150000.00")

    def test_a_holding_reports_what_it_gained_since_the_month_before(self):
        result = value(
            entries={1: entry("100"), 2: entry("1")},
            previous={1: entry("100"), 2: entry("1")},
            now=rates(btc="66000"),
            before=rates(btc="65000"),
        )
        bitcoin = next(h for h in result.holdings if h.name == "Bitcoin")
        assert bitcoin.change == Decimal("1000.00")

    def test_a_holding_bought_this_month_reports_no_gain_from_the_purchase(self):
        result = value(
            entries={1: entry("100"), 2: entry("1", "65000")},
            previous={1: entry("100")},
        )
        bitcoin = next(h for h in result.holdings if h.name == "Bitcoin")
        assert bitcoin.change == Decimal("0.00")

    def test_a_peso_unit_price_survives_being_worth_less_than_a_cent(self):
        # Rounded to cents this would read as zero, and the price column would be a lie.
        result = value(entries={3: entry("1000000")}, now=rates(ars="0.00066667"))
        pesos = next(h for h in result.holdings if h.name == "Pesos")
        assert pesos.price == Decimal("0.00066667")

    def test_a_hand_priced_asset_is_included_in_the_total(self):
        result = value(entries={5: entry("1")})
        assert result.total == Decimal("90000.00")


class TestHistory:
    def test_a_point_is_returned_for_each_month(self):
        portfolios = [
            value(month="2026-01", entries={1: entry("100")}),
            value(month="2026-02", entries={1: entry("200")}, previous={1: entry("100")}),
        ]
        assert [point.month for point in history(portfolios)] == ["2026-01", "2026-02"]

    def test_each_point_carries_the_total_for_its_month(self):
        portfolios = [value(month="2026-01", entries={1: entry("100")})]
        assert history(portfolios)[0].total == Decimal("100.00")
