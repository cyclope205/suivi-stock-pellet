"""log_consumption doit refuser une consommation antidatee qui ferait passer
le stock sous 0 a une date ULTERIEURE (consommations deja saisies apres),
comme le font deja l'edition, la suppression et l'import."""

from datetime import date

import pytest
from homeassistant.exceptions import ServiceValidationError

from custom_components.suivi_stock_pellet import (
    SERVICE_LOG_CONSUMPTION,
    SERVICE_LOG_PURCHASE,
)
from custom_components.suivi_stock_pellet.const import (
    ATTR_PRICE_EUR,
    ATTR_QTY_BAGS,
    ATTR_UNIT,
)
from test_service_handlers import _call, _setup

SEASON = "2026-2027"


def _data(qty, day, **extra):
    data = {ATTR_QTY_BAGS: qty, ATTR_UNIT: "bag", "season": SEASON, "date": day}
    data.update(extra)
    return data


async def _stocked_handlers():
    handlers, journal = await _setup()
    await handlers[SERVICE_LOG_PURCHASE](
        _call(_data(10.0, date(2026, 9, 1), **{ATTR_PRICE_EUR: 65.0}))
    )
    await handlers[SERVICE_LOG_CONSUMPTION](_call(_data(10.0, date(2026, 12, 1))))
    return handlers, journal


@pytest.mark.asyncio
async def test_backdated_consumption_that_breaks_later_stock_is_refused():
    handlers, journal = await _stocked_handlers()
    with pytest.raises(ServiceValidationError):
        await handlers[SERVICE_LOG_CONSUMPTION](_call(_data(5.0, date(2026, 10, 1))))
    assert len(journal.entries(SEASON)) == 2
    assert journal.totals(SEASON)["stock_bags_raw"] == 0.0


@pytest.mark.asyncio
async def test_backdated_consumption_that_keeps_stock_positive_is_accepted():
    handlers, journal = await _setup()
    await handlers[SERVICE_LOG_PURCHASE](
        _call(_data(10.0, date(2026, 9, 1), **{ATTR_PRICE_EUR: 65.0}))
    )
    await handlers[SERVICE_LOG_CONSUMPTION](_call(_data(3.0, date(2026, 12, 1))))
    await handlers[SERVICE_LOG_CONSUMPTION](_call(_data(2.0, date(2026, 10, 1))))
    assert journal.totals(SEASON)["stock_bags"] == 5.0


@pytest.mark.asyncio
async def test_consumption_exactly_emptying_stock_is_accepted():
    handlers, journal = await _setup()
    await handlers[SERVICE_LOG_PURCHASE](
        _call(_data(10.0, date(2026, 9, 1), **{ATTR_PRICE_EUR: 65.0}))
    )
    await handlers[SERVICE_LOG_CONSUMPTION](_call(_data(10.0, date(2026, 12, 1))))
    assert journal.totals(SEASON)["stock_bags"] == 0.0
