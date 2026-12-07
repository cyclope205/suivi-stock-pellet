"""Un export CSV puis reimport conserve l'unite saisie (kg ou sacs)."""

from datetime import date

import pytest

from custom_components.suivi_stock_pellet import (
    SERVICE_EXPORT_CSV,
    SERVICE_LOG_CONSUMPTION,
    SERVICE_LOG_PURCHASE,
)
from custom_components.suivi_stock_pellet.const import (
    ATTR_PRICE_EUR,
    ATTR_QTY_KG,
    ATTR_UNIT,
)
from custom_components.suivi_stock_pellet.csv_import import CsvImportError, parse_csv_history
from test_service_handlers import _call, _setup

SEASON = "2026-2027"


async def _export(handlers):
    result = await handlers[SERVICE_EXPORT_CSV](_call({"season": SEASON}))
    return result["csv"]


async def _roundtrip(csv_text):
    _handlers, journal2 = await _setup()
    parsed = parse_csv_history(csv_text, season_start_month=9)
    for item in parsed["entries"]:
        if item["type"] in ("purchase", "consumption"):
            item["bag_weight_kg"] = 15.0
    await journal2.async_import_entries(parsed["entries"])
    return journal2


@pytest.mark.asyncio
async def test_kg_entries_survive_export_then_import():
    handlers, journal = await _setup()
    await handlers[SERVICE_LOG_PURCHASE](
        _call(
            {
                ATTR_QTY_KG: 150.0,
                ATTR_UNIT: "kg",
                ATTR_PRICE_EUR: 97.5,
                "season": SEASON,
                "date": date(2026, 9, 1),
            }
        )
    )
    await handlers[SERVICE_LOG_CONSUMPTION](
        _call({ATTR_QTY_KG: 30.0, ATTR_UNIT: "kg", "season": SEASON, "date": date(2026, 9, 10)})
    )
    before = journal.totals(SEASON)
    csv_text = await _export(handlers)
    assert csv_text.splitlines()[1].split(";")[3] == "150.0"
    assert csv_text.splitlines()[1].split(";")[-1] == "kg"
    journal2 = await _roundtrip(csv_text)
    assert [(e["unit"], e["qty_kg"]) for e in journal2.entries(SEASON)] == [("kg", 150.0), ("kg", 30.0)]
    after = journal2.totals(SEASON)
    assert after["purchased_kg"] == pytest.approx(before["purchased_kg"])
    assert after["consumed_kg"] == pytest.approx(before["consumed_kg"])
    assert after["stock_kg"] == pytest.approx(before["stock_kg"]) == pytest.approx(120.0)


@pytest.mark.asyncio
async def test_bag_entries_export_unchanged():
    handlers, journal = await _setup()
    await handlers[SERVICE_LOG_PURCHASE](
        _call(
            {
                "qty_bags": 10.0,
                ATTR_UNIT: "bag",
                ATTR_PRICE_EUR: 65.0,
                "season": SEASON,
                "date": date(2026, 9, 1),
            }
        )
    )
    csv_text = await _export(handlers)
    lines = csv_text.strip().splitlines()
    assert lines[1].startswith("2026-2027;2026-09-01;Achat;10.0;6.5;65.0")


def test_file_without_unit_column_is_read_as_bags():
    parsed = parse_csv_history("Date;Type;Quantite\n2026-09-10;Consommation;2\n")
    assert parsed["entries"][0]["qty_bags"] == 2
    assert parsed["consumption_kg"] == 0


def test_unknown_unit_is_refused():
    with pytest.raises(CsvImportError):
        parse_csv_history("Date;Type;Quantite;Unite\n2026-09-10;Consommation;2;tonne\n")
