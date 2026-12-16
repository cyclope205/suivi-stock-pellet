"""Tests for the Suivi Pellet config flow."""

from types import SimpleNamespace

import pytest
from homeassistant.data_entry_flow import FlowResultType

from custom_components.suivi_stock_pellet.config_flow import (
    SuiviStockPelletConfigFlow,
    SuiviStockPelletOptionsFlow,
)
from custom_components.suivi_stock_pellet.const import (
    CONF_BAG_PRICE,
    CONF_BAG_WEIGHT_KG,
    CONF_CALORIFIC_VALUE,
    CONF_DISPLAY_UNIT,
    CONF_PRICE_PER_KG,
    CONF_SEASON_START_MONTH,
    DEFAULT_BAG_PRICE,
    DEFAULT_BAG_WEIGHT_KG,
    DEFAULT_CALORIFIC_VALUE,
    DEFAULT_SEASON_START_MONTH,
    DOMAIN,
)


@pytest.mark.asyncio
async def test_config_flow_bag_path():
    hass = type("Hass", (), {"data": {}})()
    flow = SuiviStockPelletConfigFlow()
    flow.hass = hass

    result = await flow.async_step_user({CONF_DISPLAY_UNIT: "bag"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "details"

    result = await flow.async_step_details(
        {
            CONF_BAG_PRICE: 7.5,
            CONF_CALORIFIC_VALUE: 4.9,
            CONF_SEASON_START_MONTH: 10,
        }
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {}
    assert result["options"][CONF_DISPLAY_UNIT] == "bag"
    assert result["options"][CONF_BAG_PRICE] == 7.5
    assert result["options"][CONF_BAG_WEIGHT_KG] == DEFAULT_BAG_WEIGHT_KG
    assert result["options"][CONF_CALORIFIC_VALUE] == 4.9
    assert result["options"][CONF_SEASON_START_MONTH] == 10


@pytest.mark.asyncio
async def test_config_flow_kg_path_derives_bag_price():
    hass = type("Hass", (), {"data": {}})()
    flow = SuiviStockPelletConfigFlow()
    flow.hass = hass

    await flow.async_step_user({CONF_DISPLAY_UNIT: "kg"})
    result = await flow.async_step_details(
        {
            CONF_PRICE_PER_KG: 0.42,
            CONF_CALORIFIC_VALUE: DEFAULT_CALORIFIC_VALUE,
            CONF_SEASON_START_MONTH: DEFAULT_SEASON_START_MONTH,
        }
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"][CONF_DISPLAY_UNIT] == "kg"
    assert result["options"][CONF_PRICE_PER_KG] == 0.42
    assert result["options"][CONF_BAG_PRICE] == DEFAULT_BAG_PRICE


def _make_options_flow(entry_id: str, seasons: set[str]):
    hass = type("Hass", (), {"data": {}})()
    hass.data.setdefault(DOMAIN, {})[entry_id] = type(
        "Journal",
        (),
        {"seasons": lambda self: seasons},
    )()

    entry = SimpleNamespace(
        entry_id=entry_id,
        options={
            CONF_DISPLAY_UNIT: "bag",
            CONF_BAG_PRICE: 6.5,
            CONF_BAG_WEIGHT_KG: DEFAULT_BAG_WEIGHT_KG,
            CONF_CALORIFIC_VALUE: DEFAULT_CALORIFIC_VALUE,
            CONF_SEASON_START_MONTH: 9,
        },
    )

    hass.config_entries = SimpleNamespace(
        async_get_known_entry=lambda requested_id: entry
        if requested_id == entry_id
        else None
    )

    class TestOptionsFlow(SuiviStockPelletOptionsFlow):
        @property
        def config_entry(self):
            return entry

    flow = TestOptionsFlow()
    flow.hass = hass
    return flow


@pytest.mark.asyncio
async def test_options_flow_locks_season_start_after_data():
    flow = _make_options_flow("test-entry", {"2025-2026"})
    await flow.async_step_init({CONF_DISPLAY_UNIT: "bag"})

    result = await flow.async_step_details(
        {
            CONF_BAG_PRICE: 6.5,
            CONF_CALORIFIC_VALUE: DEFAULT_CALORIFIC_VALUE,
            CONF_SEASON_START_MONTH: 10,
        }
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"]["base"] == "season_start_month_locked"


@pytest.mark.asyncio
async def test_options_flow_allows_season_start_without_data():
    flow = _make_options_flow("test-entry-empty", set())
    await flow.async_step_init({CONF_DISPLAY_UNIT: "bag"})

    result = await flow.async_step_details(
        {
            CONF_BAG_PRICE: 7.0,
            CONF_CALORIFIC_VALUE: DEFAULT_CALORIFIC_VALUE,
            CONF_SEASON_START_MONTH: 10,
        }
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_SEASON_START_MONTH] == 10


@pytest.mark.asyncio
async def test_options_flow_obligation_notify_options_saved():
    from custom_components.suivi_stock_pellet.const import (
        CONF_OBLIGATION_NOTIFY_DAYS,
        CONF_OBLIGATION_NOTIFY_SERVICE,
    )

    flow = _make_options_flow("test-entry-notify", set())
    await flow.async_step_init({CONF_DISPLAY_UNIT: "bag"})
    result = await flow.async_step_details(
        {
            CONF_BAG_PRICE: 6.5,
            CONF_CALORIFIC_VALUE: DEFAULT_CALORIFIC_VALUE,
            CONF_SEASON_START_MONTH: 9,
            CONF_OBLIGATION_NOTIFY_DAYS: 14,
            CONF_OBLIGATION_NOTIFY_SERVICE: [
                " notify.mobile_app_tel ",
                "notify.mobile_app_ginie",
                "notify.mobile_app_tel",
            ],
        }
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_OBLIGATION_NOTIFY_DAYS] == 14
    assert result["data"][CONF_OBLIGATION_NOTIFY_SERVICE] == [
        "notify.mobile_app_tel",
        "notify.mobile_app_ginie",
    ]


@pytest.mark.asyncio
async def test_options_flow_rejects_invalid_notify_service():
    from custom_components.suivi_stock_pellet.const import CONF_OBLIGATION_NOTIFY_SERVICE

    flow = _make_options_flow("test-entry-badnotify", set())
    await flow.async_step_init({CONF_DISPLAY_UNIT: "bag"})
    result = await flow.async_step_details(
        {
            CONF_BAG_PRICE: 6.5,
            CONF_CALORIFIC_VALUE: DEFAULT_CALORIFIC_VALUE,
            CONF_SEASON_START_MONTH: 9,
            CONF_OBLIGATION_NOTIFY_SERVICE: "light.turn_on",
        }
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"][CONF_OBLIGATION_NOTIFY_SERVICE] == "invalid_notify_service"


def test_initial_setup_form_has_no_obligation_fields():
    from custom_components.suivi_stock_pellet.config_flow import _details_schema
    from custom_components.suivi_stock_pellet.const import CONF_OBLIGATION_NOTIFY_DAYS

    schema = _details_schema(
        display_unit="bag", bag_price=1, price_per_kg=1, calorific_value=4.9,
        season_start_month=9, default_bag_qty=1,
    )
    assert CONF_OBLIGATION_NOTIFY_DAYS not in {str(k) for k in schema.schema}


def test_notify_service_choices_list_installation_services():
    from types import SimpleNamespace as NS
    from custom_components.suivi_stock_pellet.config_flow import notify_service_choices_for

    hass = NS(services=NS(async_services=lambda: {
        "notify": {"mobile_app_tel_fred": 1, "notify": 1, "send_message": 1,
                   "persistent_notification": 1, "mobile_app_ginie": 1},
        "light": {"turn_on": 1},
    }))
    # Seuls les telephones sont proposes (pas notify.notify ni les enceintes).
    assert notify_service_choices_for(hass) == [
        "notify.mobile_app_ginie", "notify.mobile_app_tel_fred",
    ]
    # Les cibles deja choisies restent proposees meme si elles ont disparu
    # (liste, ou ancienne valeur en chaine).
    assert "notify.ancien" in notify_service_choices_for(hass, ["notify.ancien"])
    assert "notify.ancien" in notify_service_choices_for(hass, "notify.ancien")


def test_notify_service_choices_include_notify_entities_but_not_speakers():
    from types import SimpleNamespace as NS
    from custom_components.suivi_stock_pellet.config_flow import notify_service_choices_for

    hass = NS(
        services=NS(async_services=lambda: {
            "notify": {"mobile_app_tel": 1, "alexa_media_salon": 1},
        }),
        states=NS(async_all=lambda domain: [NS(entity_id="notify.telegram_fred")]),
    )
    assert notify_service_choices_for(hass) == [
        "notify.mobile_app_tel", "notify.telegram_fred",
    ]


def test_notify_service_choices_without_services_is_empty():
    from custom_components.suivi_stock_pellet.config_flow import notify_service_choices_for

    assert notify_service_choices_for(object()) == []


@pytest.mark.asyncio
async def test_options_flow_clearing_notify_service_erases_it():
    from custom_components.suivi_stock_pellet.const import CONF_OBLIGATION_NOTIFY_SERVICE

    flow = _make_options_flow("test-entry-clear", set())
    flow.config_entry.options[CONF_OBLIGATION_NOTIFY_SERVICE] = ["notify.mobile_app_tel"]
    await flow.async_step_init({CONF_DISPLAY_UNIT: "bag"})
    result = await flow.async_step_details(
        {CONF_BAG_PRICE: 6.5, CONF_CALORIFIC_VALUE: DEFAULT_CALORIFIC_VALUE,
         CONF_SEASON_START_MONTH: 9}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_OBLIGATION_NOTIFY_SERVICE] == []
