"""Tests for the SQLite store."""

from decimal import Decimal

from app.models import AssetInput, AssetKind, EntryInput

from .conftest import rates


def dollars(name="Dollars"):
    return AssetInput(name=name, kind=AssetKind.USD, manual_price_usd=None)


class TestAddAsset:
    def test_a_stored_asset_can_be_read_back_by_its_id(self, store):
        created = store.add_asset(dollars())
        assert store.asset(created.id).name == "Dollars"

    def test_a_stored_asset_keeps_its_kind(self, store):
        created = store.add_asset(
            AssetInput(name="Bitcoin", kind=AssetKind.BTC, manual_price_usd=None)
        )
        assert store.asset(created.id).kind is AssetKind.BTC

    def test_a_hand_priced_asset_keeps_its_price_exactly(self, store):
        created = store.add_asset(
            AssetInput(name="Flat", kind=AssetKind.MANUAL, manual_price_usd=Decimal("90000.55"))
        )
        assert store.asset(created.id).manual_price_usd == Decimal("90000.55")

    def test_a_name_is_stripped_of_surrounding_space(self, store):
        created = store.add_asset(AssetInput(name="  Dollars  ", kind=AssetKind.USD))
        assert store.asset(created.id).name == "Dollars"


class TestAssets:
    def test_assets_come_back_ordered_by_name(self, store):
        store.add_asset(dollars("Zeta"))
        store.add_asset(dollars("alpha"))
        assert [asset.name for asset in store.assets()] == ["alpha", "Zeta"]


class TestAsset:
    def test_an_unknown_id_has_no_asset(self, store):
        assert store.asset(404) is None


class TestUpdateAsset:
    def test_an_edited_asset_keeps_its_new_name(self, store):
        created = store.add_asset(dollars())
        store.update_asset(created.id, dollars("Savings"))
        assert store.asset(created.id).name == "Savings"

    def test_editing_an_unknown_asset_reports_nothing_changed(self, store):
        assert store.update_asset(404, dollars()) is None


class TestDeleteAsset:
    def test_a_deleted_asset_can_no_longer_be_read(self, store):
        created = store.add_asset(dollars())
        store.delete_asset(created.id)
        assert store.asset(created.id) is None

    def test_deleting_an_unknown_asset_reports_nothing_removed(self, store):
        assert store.delete_asset(404) is False

    def test_deleting_an_asset_removes_the_entries_recorded_against_it(self, store):
        created = store.add_asset(dollars())
        store.save_entries("2026-01", [EntryInput(asset_id=created.id, quantity=Decimal("5"))])
        store.delete_asset(created.id)
        assert store.entries("2026-01") == {}


class TestSaveEntries:
    def test_a_saved_quantity_is_read_back_exactly(self, store):
        created = store.add_asset(dollars())
        store.save_entries(
            "2026-01", [EntryInput(asset_id=created.id, quantity=Decimal("0.00000001"))]
        )
        quantity, _ = store.entries("2026-01")[created.id]
        assert quantity == Decimal("0.00000001")

    def test_a_saved_contribution_is_read_back_exactly(self, store):
        created = store.add_asset(dollars())
        store.save_entries(
            "2026-01",
            [EntryInput(asset_id=created.id, quantity=Decimal("1"),
                        contribution_usd=Decimal("123.45"))],
        )
        _, contribution = store.entries("2026-01")[created.id]
        assert contribution == Decimal("123.45")

    def test_saving_a_month_again_replaces_what_was_there(self, store):
        created = store.add_asset(dollars())
        store.save_entries("2026-01", [EntryInput(asset_id=created.id, quantity=Decimal("5"))])
        store.save_entries("2026-01", [])
        assert store.entries("2026-01") == {}

    def test_an_entry_for_an_unknown_asset_is_not_stored(self, store):
        store.save_entries("2026-01", [EntryInput(asset_id=999, quantity=Decimal("5"))])
        assert store.entries("2026-01") == {}

    def test_saving_reports_how_many_entries_were_kept(self, store):
        created = store.add_asset(dollars())
        saved = store.save_entries(
            "2026-01",
            [
                EntryInput(asset_id=created.id, quantity=Decimal("5")),
                EntryInput(asset_id=999, quantity=Decimal("5")),
            ],
        )
        assert saved == 1

    def test_one_month_does_not_disturb_another(self, store):
        created = store.add_asset(dollars())
        store.save_entries("2026-01", [EntryInput(asset_id=created.id, quantity=Decimal("5"))])
        store.save_entries("2026-02", [EntryInput(asset_id=created.id, quantity=Decimal("9"))])
        quantity, _ = store.entries("2026-01")[created.id]
        assert quantity == Decimal("5")


class TestMonths:
    def test_months_come_back_oldest_first(self, store):
        created = store.add_asset(dollars())
        for month in ("2026-03", "2026-01", "2026-02"):
            store.save_entries(month, [EntryInput(asset_id=created.id, quantity=Decimal("1"))])
        assert store.months() == ["2026-01", "2026-02", "2026-03"]


class TestSaveRates:
    def test_saved_rates_are_read_back_for_that_month(self, store):
        store.save_rates("2026-01", rates(btc="65000"))
        assert store.rates("2026-01").btc == Decimal("65000")

    def test_a_month_without_saved_rates_has_none(self, store):
        assert store.rates("2026-01") is None

    def test_saving_rates_again_replaces_them(self, store):
        store.save_rates("2026-01", rates(btc="65000"))
        store.save_rates("2026-01", rates(btc="70000"))
        assert store.rates("2026-01").btc == Decimal("70000")

    def test_an_unavailable_rate_is_stored_as_absent(self, store):
        store.save_rates("2026-01", rates(spx=None))
        assert store.rates("2026-01").spx is None


class TestDeleteMonth:
    def test_a_deleted_month_has_no_entries(self, store):
        created = store.add_asset(dollars())
        store.save_entries("2026-01", [EntryInput(asset_id=created.id, quantity=Decimal("5"))])
        store.delete_month("2026-01")
        assert store.entries("2026-01") == {}

    def test_a_deleted_month_has_no_rates(self, store):
        created = store.add_asset(dollars())
        store.save_entries("2026-01", [EntryInput(asset_id=created.id, quantity=Decimal("5"))])
        store.save_rates("2026-01", rates())
        store.delete_month("2026-01")
        assert store.rates("2026-01") is None

    def test_deleting_an_unrecorded_month_reports_nothing_removed(self, store):
        assert store.delete_month("2026-01") is False
