"""Values a month's holdings and works out what of the change was actually a gain."""

from decimal import Decimal

from .models import AssetKind, Currency, HistoryPoint, Holding, Portfolio
from .money import as_money, as_units, percentage

ZERO = Decimal("0")


def unit_price_usd(asset, rates):
    """Return what one unit of `asset` is worth in dollars, or None if it is unknown.

    An asset priced by hand is worth whatever price was recorded against it; the rest
    are worth whatever the providers last reported.
    """
    if asset.kind is AssetKind.USD:
        return Decimal(1)
    if asset.kind is AssetKind.MANUAL:
        return asset.manual_price_usd
    return {
        AssetKind.ARS: rates.ars,
        AssetKind.BTC: rates.btc,
        AssetKind.SPX: rates.spx,
    }.get(asset.kind)


def to_currency(amount_usd, currency, rates):
    """Return `amount_usd` expressed in `currency`.

    Falls back to the dollar amount when the peso rate is unknown, so a provider
    outage shows slightly wrong units rather than an empty page.
    """
    if currency is Currency.USD:
        return amount_usd
    if rates.ars_per_usd:
        return amount_usd * rates.ars_per_usd
    return amount_usd


def value_month(month, assets, entries, previous_entries, rates, previous_rates, currency):
    """Return `month` valued in `currency`, against the month before it.

    `entries` and `previous_entries` map asset id to a (quantity, contribution) pair.
    Each month is valued at its own rates, so a change in price shows as a gain rather
    than being flattened away.

    A month with nothing before it is a baseline: its gain is zero, because there is no
    earlier position for it to have grown from.
    """
    by_id = {asset.id: asset for asset in assets}
    is_baseline = not previous_entries

    total = ZERO
    previous_total = ZERO
    contributions = ZERO
    holdings = []
    unpriced = []

    for asset_id, (quantity, contribution) in entries.items():
        asset = by_id.get(asset_id)
        if asset is None:
            continue

        price_usd = unit_price_usd(asset, rates)
        if price_usd is None:
            unpriced.append(asset.name)
            price_usd = ZERO

        value = to_currency(quantity * price_usd, currency, rates)
        moved_in = to_currency(contribution, currency, rates)

        previous_quantity, _ = previous_entries.get(asset_id, (ZERO, ZERO))
        previous_price = unit_price_usd(asset, previous_rates) or ZERO
        was_worth = to_currency(previous_quantity * previous_price, currency, previous_rates)

        change = None if is_baseline else value - was_worth - moved_in

        total += value
        previous_total += was_worth
        contributions += moved_in

        holdings.append(
            Holding(
                asset_id=asset.id,
                name=asset.name,
                kind=asset.kind,
                quantity=quantity,
                # Not rounded to cents: a peso is worth about US$0.00067, which
                # cents would flatten to zero.
                price=as_units(to_currency(price_usd, currency, rates)),
                value=as_money(value),
                contribution=as_money(moved_in),
                share=None,
                change=None if change is None else as_money(change),
                change_percentage=(
                    None if change is None else percentage(change, was_worth + moved_in)
                ),
                priced=asset.name not in unpriced,
            )
        )

    for holding in holdings:
        holding.share = percentage(holding.value, as_money(total))

    holdings.sort(key=lambda holding: holding.value, reverse=True)

    gain = ZERO if is_baseline else total - previous_total - contributions

    return Portfolio(
        month=month,
        currency=currency,
        total=as_money(total),
        contributions=as_money(contributions),
        previous_total=as_money(previous_total),
        gain=as_money(gain),
        gain_percentage=(
            None if is_baseline else percentage(gain, previous_total + contributions)
        ),
        holdings=holdings,
        unpriced=sorted(set(unpriced)),
    )


def history(portfolios):
    """Return one point per valued month, oldest first."""
    return [
        HistoryPoint(
            month=portfolio.month,
            total=portfolio.total,
            contributions=portfolio.contributions,
            gain=portfolio.gain,
            gain_percentage=portfolio.gain_percentage,
        )
        for portfolio in portfolios
    ]
