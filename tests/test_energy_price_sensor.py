"""Tests du capteur "Prix du kWh" (EUR/kWh) pour le tableau de bord Energie.

Meme approche que test_journal.py : pas de fixture Home Assistant, le
journal est alimente directement et dt_util.now() est fige.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.suivi_stock_pellet.const import CONF_CALORIFIC_VALUE
from custom_components.suivi_stock_pellet.journal import PelletJournal
from custom_components.suivi_stock_pellet.sensor import (
    PelletEnergyPriceSensor,
    energy_price_eur_per_kwh,
)


def run(coro):
    return asyncio.run(coro)


def _journal() -> PelletJournal:
    journal = PelletJournal(MagicMock(), "test_entry")
    journal._async_save = AsyncMock()
    return journal


def _sensor(journal, options=None) -> PelletEnergyPriceSensor:
    entry = SimpleNamespace(entry_id="abc", title="Granules", options=options or {})
    return PelletEnergyPriceSensor(entry, journal)


def _value(sensor, today=datetime(2025, 12, 1, 12, 0)):
    with patch(
        "custom_components.suivi_stock_pellet.sensor.dt_util.now", return_value=today
    ):
        return sensor.native_value


def test_unit_and_identity():
    sensor = _sensor(_journal())
    assert sensor.native_unit_of_measurement == "EUR/kWh"
    assert sensor.unique_id == "abc_prix_kwh"
    assert sensor.extra_state_attributes["suivi_stock_pellet_key"] == "prix_kwh"


def test_none_without_any_purchase():
    assert _value(_sensor(_journal())) is None


def test_price_matches_card_cost_and_energy_sensor():
    journal = _journal()
    run(journal.async_add_entry("2025-2026", "purchase", 10, "2025-09-05", price_eur=65.0))
    run(journal.async_add_entry("2025-2026", "purchase", 10, "2025-10-05", price_eur=70.0))
    run(journal.async_add_entry("2025-2026", "consumption", 4, "2025-11-01"))
    totals = journal.totals("2025-2026", as_of_date="2025-12-01")
    price = _value(_sensor(journal))
    # Meme chiffre que la tuile "Cout consomme" de la carte : kg x prix moyen/kg.
    card_cost = totals["consumed_kg"] * totals["avg_price_per_kg"]
    assert round(totals["consumed_kwh"] * price, 1) == round(card_cost, 1)


def test_gap_with_card_cost_stays_within_rounding_bound():
    journal = _journal()
    run(journal.async_add_entry("2025-2026", "purchase", 63, "2025-09-05", price_eur=441.0))
    run(journal.async_add_entry("2025-2026", "purchase", 64, "2025-10-05", price_eur=480.0))
    for day, bags in (("2025-10-10", 20), ("2025-11-10", 25), ("2025-11-25", 7), ("2025-12-01", 30)):
        run(journal.async_add_entry("2025-2026", "consumption", bags, day))
    totals = journal.totals("2025-2026", as_of_date="2025-12-01")
    price = _value(_sensor(journal))
    card_cost = totals["consumed_kg"] * totals["avg_price_per_kg"]
    gap = abs(totals["consumed_kwh"] * price - card_cost)
    # Prix arrondi a 4 decimales : au plus 0,00005 EUR par kWh, plus une
    # marge de 0,01 EUR pour les arrondis de totals() (2 et 6 decimales).
    assert gap <= 0.00005 * totals["consumed_kwh"] + 0.01
    assert gap / card_cost < 0.001


def test_uses_calorific_value_of_consumption_entries():
    journal = _journal()
    run(journal.async_add_entry("2025-2026", "purchase", 10, "2025-09-05", price_eur=65.0))
    run(
        journal.async_add_entry(
            "2025-2026", "consumption", 2, "2025-11-01", calorific_value=5.0
        )
    )
    totals = journal.totals("2025-2026", as_of_date="2025-12-01")
    expected = round(totals["avg_price_per_kg"] / 5.0, 4)
    assert _value(_sensor(journal)) == expected


def test_falls_back_to_configured_calorific_value_without_consumption():
    journal = _journal()
    run(journal.async_add_entry("2025-2026", "purchase", 10, "2025-09-05", price_eur=65.0))
    totals = journal.totals("2025-2026", as_of_date="2025-12-01")
    value = _value(_sensor(journal, {CONF_CALORIFIC_VALUE: 4.0}))
    assert value == round(totals["avg_price_per_kg"] / 4.0, 4)


def test_carried_over_stock_value_is_included():
    journal = _journal()
    run(journal.async_add_entry("2025-2026", "purchase", 10, "2025-09-05", price_eur=65.0))
    run(journal.async_add_entry("2025-2026", "consumption", 4, "2025-10-01"))
    run(journal.async_add_entry("2026-2027", "purchase", 5, "2026-09-10", price_eur=40.0))
    totals = journal.totals("2026-2027", as_of_date="2026-12-01")
    assert totals["stock_initial_value_eur"] > 0
    value = _value(_sensor(journal), today=datetime(2026, 12, 1, 12, 0))
    # Pas de consommation cette saison : pouvoir calorifique par defaut (4,8).
    assert value == round(totals["avg_price_per_kg"] / 4.8, 4)


def test_pure_function_edge_cases():
    assert energy_price_eur_per_kwh({}, 4.8) is None
    assert energy_price_eur_per_kwh({"avg_price_per_kg": 0.5}, 0) is None
    assert energy_price_eur_per_kwh({"avg_price_per_kg": 0.48}, 4.8) == 0.1
    totals = {"avg_price_per_kg": 0.48, "consumed_kg": 10, "consumed_kwh": 40}
    assert energy_price_eur_per_kwh(totals, 4.8) == 0.12
