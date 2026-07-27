"""Tests for the HTTP surface."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_prices, get_store
from app.storage import Store

from .conftest import StubPrices, rates


@pytest.fixture
def client(tmp_path):
    """Return a client backed by a database and price source of its own."""
    store = Store(str(tmp_path / "api.db"))
    prices = StubPrices()
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_prices] = lambda: prices
    with TestClient(app) as test_client:
        test_client.prices = prices
        yield test_client
    app.dependency_overrides.clear()
    store.close()


def add_asset(client, name="Dollars", kind="usd", price=None):
    body = {"name": name, "kind": kind, "manual_price_usd": price}
    return client.post("/api/assets", json=body).json()


def save(client, month, entries):
    return client.put(f"/api/entries/{month}", json=entries)


class TestHealth:
    def test_the_version_is_reported(self, client):
        assert client.get("/api/health").json()["version"]

    def test_a_working_source_is_reported_as_available(self, client):
        assert client.get("/api/health").json()["sources"]["btc"] is True

    def test_an_unavailable_source_is_reported_as_such(self, client):
        client.prices.served = rates(btc=None)
        assert client.get("/api/health").json()["sources"]["btc"] is False


class TestCreateAsset:
    def test_creating_an_asset_answers_created(self, client):
        response = client.post("/api/assets", json={"name": "Dollars", "kind": "usd"})
        assert response.status_code == 201

    def test_a_created_asset_appears_in_the_list(self, client):
        created = add_asset(client, "Bitcoin", "btc")
        listed = client.get("/api/assets").json()
        assert [a for a in listed if a["id"] == created["id"]][0]["name"] == "Bitcoin"

    def test_a_blank_name_is_rejected(self, client):
        response = client.post("/api/assets", json={"name": "   ", "kind": "usd"})
        assert response.status_code == 422

    def test_an_unknown_kind_is_rejected(self, client):
        response = client.post("/api/assets", json={"name": "Gold", "kind": "gold"})
        assert response.status_code == 422

    def test_a_hand_priced_asset_keeps_its_price(self, client):
        created = add_asset(client, "Flat", "manual", "90000.55")
        assert created["manual_price_usd"] == "90000.55"


class TestEditAsset:
    def test_an_edited_asset_reports_its_new_name(self, client):
        created = add_asset(client)
        response = client.put(
            f"/api/assets/{created['id']}", json={"name": "Savings", "kind": "usd"}
        )
        assert response.json()["name"] == "Savings"

    def test_editing_an_unknown_asset_is_not_found(self, client):
        response = client.put("/api/assets/404", json={"name": "x", "kind": "usd"})
        assert response.status_code == 404


class TestDeleteAsset:
    def test_a_deleted_asset_is_no_longer_listed(self, client):
        created = add_asset(client)
        client.delete(f"/api/assets/{created['id']}")
        assert [a for a in client.get("/api/assets").json() if a["id"] == created["id"]] == []

    def test_deleting_an_unknown_asset_is_not_found(self, client):
        assert client.delete("/api/assets/404").status_code == 404


class TestWriteEntries:
    def test_saving_reports_how_many_entries_were_kept(self, client):
        asset = add_asset(client)
        response = save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "100"}])
        assert response.json()["saved"] == 1

    def test_a_saved_month_is_listed(self, client):
        asset = add_asset(client)
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "100"}])
        assert "2026-01" in client.get("/api/months").json()

    def test_a_saved_quantity_is_read_back(self, client):
        asset = add_asset(client)
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "100.5"}])
        entries = client.get("/api/entries/2026-01").json()
        assert entries[0]["quantity"] == "100.5"

    def test_a_malformed_month_is_rejected(self, client):
        assert save(client, "January", []).status_code == 422

    def test_a_month_outside_the_calendar_is_rejected(self, client):
        assert save(client, "2026-13", []).status_code == 422

    def test_a_negative_quantity_is_rejected(self, client):
        asset = add_asset(client)
        response = save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "-5"}])
        assert response.status_code == 422

    def test_saving_records_the_rates_the_month_is_valued_at(self, client):
        asset = add_asset(client, "Bitcoin", "btc")
        client.prices.served = rates(btc="65000")
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "1"}])
        client.prices.served = rates(btc="99999")
        portfolio = client.get("/api/portfolio/2026-01").json()
        assert portfolio["total"] == "65000.00"


class TestReadPortfolio:
    def test_the_total_is_every_holding_valued(self, client):
        asset = add_asset(client)
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "1000"}])
        assert client.get("/api/portfolio/2026-01").json()["total"] == "1000.00"

    def test_a_month_that_was_never_saved_is_worth_nothing(self, client):
        assert client.get("/api/portfolio/2026-01").json()["total"] == "0.00"

    def test_a_contribution_is_not_reported_as_a_gain(self, client):
        asset = add_asset(client)
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "1000"}])
        save(
            client, "2026-02",
            [{"asset_id": asset["id"], "quantity": "1500", "contribution_usd": "500"}],
        )
        assert client.get("/api/portfolio/2026-02").json()["gain"] == "0.00"

    def test_a_price_rise_between_months_is_reported_as_a_gain(self, client):
        asset = add_asset(client, "Bitcoin", "btc")
        client.prices.served = rates(btc="60000")
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "1"}])
        client.prices.served = rates(btc="66000")
        save(client, "2026-02", [{"asset_id": asset["id"], "quantity": "1"}])
        assert client.get("/api/portfolio/2026-02").json()["gain"] == "6000.00"

    def test_the_first_month_reports_no_gain(self, client):
        asset = add_asset(client)
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "1000"}])
        assert client.get("/api/portfolio/2026-01").json()["gain"] == "0.00"

    def test_a_portfolio_can_be_reported_in_pesos(self, client):
        asset = add_asset(client)
        client.prices.served = rates(ars_per_usd="1500")
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "100"}])
        response = client.get("/api/portfolio/2026-01", params={"currency": "ars"})
        assert response.json()["total"] == "150000.00"

    def test_an_unpriced_asset_is_named(self, client):
        asset = add_asset(client, "Bitcoin", "btc")
        client.prices.served = rates(btc=None)
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "1"}])
        assert client.get("/api/portfolio/2026-01").json()["unpriced"] == ["Bitcoin"]

    def test_a_malformed_month_is_rejected(self, client):
        assert client.get("/api/portfolio/nope").status_code == 422


class TestReadHistory:
    def test_a_point_is_returned_for_each_saved_month(self, client):
        asset = add_asset(client)
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "100"}])
        save(client, "2026-02", [{"asset_id": asset["id"], "quantity": "200"}])
        assert [p["month"] for p in client.get("/api/history").json()] == ["2026-01", "2026-02"]

    def test_history_is_empty_before_anything_is_saved(self, client):
        assert client.get("/api/history").json() == []

    def test_each_point_carries_its_months_total(self, client):
        asset = add_asset(client)
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "100"}])
        assert client.get("/api/history").json()[0]["total"] == "100.00"


class TestDeleteMonth:
    def test_a_deleted_month_is_no_longer_listed(self, client):
        asset = add_asset(client)
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "100"}])
        client.delete("/api/entries/2026-01")
        assert client.get("/api/months").json() == []

    def test_deleting_an_unrecorded_month_is_not_found(self, client):
        assert client.delete("/api/entries/2026-01").status_code == 404


class TestMoneyPrecision:
    def test_a_satoshi_survives_the_round_trip(self, client):
        asset = add_asset(client, "Bitcoin", "btc")
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "0.00000001"}])
        assert client.get("/api/entries/2026-01").json()[0]["quantity"] == "0.00000001"

    def test_a_total_is_not_rounded_through_a_float(self, client):
        asset = add_asset(client, "Flat", "manual", "0.1")
        save(client, "2026-01", [{"asset_id": asset["id"], "quantity": "3"}])
        assert client.get("/api/portfolio/2026-01").json()["total"] == "0.30"
