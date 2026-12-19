"""Tests de l'"Obligation annuelle" (entretien du poele, ramonage).

Couvre : calcul des echeances et des couleurs, stockage par poele,
notification unique, rattrapage apres redemarrage, service set_obligation
et isolation vis-a-vis du journal (aucun cout, aucune saisie d'historique).
"""

from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.core import CoreState
from homeassistant.exceptions import ServiceValidationError

from custom_components.suivi_stock_pellet import DOMAIN, async_setup_entry
from custom_components.suivi_stock_pellet.const import (
    OBLIGATION_KIND_ENTRETIEN,
    OBLIGATION_KIND_RAMONAGE,
    SERVICE_SET_OBLIGATION,
)
from custom_components.suivi_stock_pellet.journal import PelletJournal
from custom_components.suivi_stock_pellet.obligations import (
    STATE_OK,
    STATE_OVERDUE,
    STATE_SOON,
    ObligationManager,
    active_poeles,
    add_months,
    next_due_date,
    obligation_state,
)

E = OBLIGATION_KIND_ENTRETIEN
R = OBLIGATION_KIND_RAMONAGE


@pytest.fixture(autouse=True)
def _no_dispatcher():
    with patch("custom_components.suivi_stock_pellet.async_dispatcher_send"):
        yield


def _manager(has_service=True):
    hass = MagicMock()
    hass.services.async_call = AsyncMock()
    hass.services.has_service = MagicMock(return_value=has_service)
    manager = ObligationManager(hass, "entry")
    manager._store = MagicMock()
    manager._store.async_save = AsyncMock()
    manager._store.async_load = AsyncMock(return_value=None)
    return manager, hass


# --- Calcul des dates et des couleurs -------------------------------------

def test_add_months_clamps_end_of_month():
    assert add_months(date(2024, 2, 29), 12) == date(2025, 2, 28)
    assert add_months(date(2025, 1, 31), 1) == date(2025, 2, 28)
    assert add_months(date(2025, 3, 15), -1) == date(2025, 2, 15)
    assert add_months(date(2025, 12, 31), 2) == date(2026, 2, 28)


def test_next_due_is_twelve_months_later():
    assert next_due_date(date(2025, 6, 10)) == date(2026, 6, 10)


def test_state_green_for_first_eleven_months():
    last = date(2025, 6, 10)  # echeance 2026-06-10, orange des 2026-05-10
    assert obligation_state(last, date(2025, 6, 10)) == STATE_OK
    assert obligation_state(last, date(2026, 5, 9)) == STATE_OK


def test_state_orange_last_month_including_due_day():
    last = date(2025, 6, 10)
    assert obligation_state(last, date(2026, 5, 10)) == STATE_SOON
    assert obligation_state(last, date(2026, 6, 10)) == STATE_SOON


def test_state_red_once_exceeded():
    last = date(2025, 6, 10)
    assert obligation_state(last, date(2026, 6, 11)) == STATE_OVERDUE
    assert obligation_state(last, date(2030, 1, 1)) == STATE_OVERDUE


def test_state_leap_day():
    last = date(2024, 2, 29)
    assert next_due_date(last) == date(2025, 2, 28)
    assert obligation_state(last, date(2025, 3, 1)) == STATE_OVERDUE


def test_active_poeles_needs_two_names():
    assert active_poeles(None) == [""]
    assert active_poeles(["Salon"]) == [""]
    assert active_poeles(["Salon", "Cave"]) == ["Salon", "Cave"]


# --- Stockage, par poele -----------------------------------------------------

@pytest.mark.asyncio
async def test_set_and_clear_date():
    manager, _ = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))
    assert manager.get_date("", E) == date(2025, 6, 10)
    assert manager.get_date("", R) is None
    await manager.async_set_date("", E, None)
    assert manager.get_date("", E) is None
    assert manager._store.async_save.await_count == 2


@pytest.mark.asyncio
async def test_dates_are_independent_per_poele_and_kind():
    manager, _ = _manager()
    await manager.async_set_date("Salon", E, date(2025, 1, 5))
    await manager.async_set_date("Cave", E, date(2025, 9, 1))
    await manager.async_set_date("Cave", R, date(2025, 10, 1))
    assert manager.get_date("Salon", E) == date(2025, 1, 5)
    assert manager.get_date("Salon", R) is None
    assert manager.get_date("Cave", E) == date(2025, 9, 1)
    assert manager.get_date("Cave", R) == date(2025, 10, 1)


@pytest.mark.asyncio
async def test_unknown_kind_and_out_of_range_date_rejected():
    manager, _ = _manager()
    with pytest.raises(ValueError):
        await manager.async_set_date("", "autre", date(2025, 1, 1))
    with pytest.raises(ValueError):
        await manager.async_set_date("", E, date(1500, 1, 1))
    manager._store.async_save.assert_not_awaited()


@pytest.mark.asyncio
async def test_load_ignores_corrupted_data():
    manager, _ = _manager()
    manager._store.async_load = AsyncMock(
        return_value={
            "dates": {
                "": {"entretien": "2025-06-10", "ramonage": "pas-une-date", "x": "2025-01-01"},
                "Cave": "oops",
                3: {"entretien": "2025-01-01"},
            },
            "notified": {"|entretien": "2026-06-10", "bad": 5},
        }
    )
    await manager.async_load()
    assert manager.get_date("", E) == date(2025, 6, 10)
    assert manager.get_date("", R) is None
    assert manager.get_date("Cave", E) is None
    assert manager._data["notified"] == {"|entretien": "2026-06-10"}


@pytest.mark.asyncio
async def test_rows_snapshot_for_card():
    manager, _ = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))
    rows = manager.rows(date(2026, 5, 20), [])
    assert [(r["poele"], r["kind"]) for r in rows] == [("", E), ("", R)]
    assert rows[0]["state"] == STATE_SOON
    assert rows[0]["next_due"] == "2026-06-10"
    assert rows[0]["days_left"] == 21
    assert rows[1]["date"] is None and rows[1]["state"] is None


@pytest.mark.asyncio
async def test_rows_one_pair_per_poele_with_two_stoves():
    manager, _ = _manager()
    rows = manager.rows(date(2026, 1, 1), ["Salon", "Cave"])
    assert [(r["poele"], r["kind"]) for r in rows] == [
        ("Salon", E), ("Salon", R), ("Cave", E), ("Cave", R),
    ]


# --- Notifications -----------------------------------------------------------

@pytest.mark.asyncio
async def test_no_notification_before_window():
    manager, hass = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))  # echeance 2026-06-10
    sent = await manager.async_check_notifications(date(2026, 5, 10), 30, None, [])
    assert sent == 0
    hass.services.async_call.assert_not_awaited()


@pytest.mark.asyncio
async def test_notification_sent_once_per_due_date():
    manager, hass = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))
    assert await manager.async_check_notifications(date(2026, 5, 11), 30, None, []) == 1
    call = hass.services.async_call.await_args_list[0]
    assert call.args[:2] == ("persistent_notification", "create")
    assert call.args[2]["title"] == "Obligation annuelle"
    # Deuxieme controle, meme jour puis jours suivants : rien de plus.
    assert await manager.async_check_notifications(date(2026, 5, 11), 30, None, []) == 0
    assert await manager.async_check_notifications(date(2026, 6, 1), 30, None, []) == 0
    assert hass.services.async_call.await_count == 1


@pytest.mark.asyncio
async def test_notification_default_window_is_exact_day():
    manager, hass = _manager()
    await manager.async_set_date("", R, date(2025, 6, 10))  # 2026-06-10 - 30 j = 2026-05-11
    assert await manager.async_check_notifications(date(2026, 5, 10), 30, None, []) == 0
    assert await manager.async_check_notifications(date(2026, 5, 11), 30, None, []) == 1


@pytest.mark.asyncio
async def test_startup_catch_up_after_missed_day():
    """HA etait eteint le jour prevu : le controle suivant rattrape."""
    manager, hass = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))
    assert await manager.async_check_notifications(date(2026, 6, 2), 30, None, []) == 1


@pytest.mark.asyncio
async def test_marker_survives_restart():
    manager, hass = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))
    await manager.async_check_notifications(date(2026, 5, 20), 30, None, [])
    saved = manager._store.async_save.await_args.args[0]

    again, hass2 = _manager()
    again._store.async_load = AsyncMock(return_value=saved)
    await again.async_load()
    assert await again.async_check_notifications(date(2026, 5, 21), 30, None, []) == 0
    hass2.services.async_call.assert_not_awaited()


@pytest.mark.asyncio
async def test_changing_date_clears_marker_and_recalculates():
    manager, hass = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))
    await manager.async_check_notifications(date(2026, 5, 20), 30, None, [])
    # Nouvelle intervention : echeance repoussee, plus de notification.
    await manager.async_set_date("", E, date(2026, 5, 25))
    assert await manager.async_check_notifications(date(2026, 5, 26), 30, None, []) == 0
    # Puis, dans la nouvelle fenetre, une nouvelle notification part.
    assert await manager.async_check_notifications(date(2027, 5, 1), 30, None, []) == 1


@pytest.mark.asyncio
async def test_configured_notify_days_respected():
    manager, _ = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))
    assert await manager.async_check_notifications(date(2026, 5, 20), 7, None, []) == 0
    assert await manager.async_check_notifications(date(2026, 6, 3), 7, None, []) == 1


@pytest.mark.asyncio
async def test_each_poele_notified_separately():
    manager, hass = _manager()
    await manager.async_set_date("Salon", E, date(2025, 6, 10))
    await manager.async_set_date("Cave", E, date(2025, 12, 1))
    poeles = ["Salon", "Cave"]
    assert await manager.async_check_notifications(date(2026, 5, 20), 30, None, poeles) == 1
    assert "Salon" in hass.services.async_call.await_args.args[2]["message"]


@pytest.mark.asyncio
async def test_device_notification_sent_when_service_configured():
    manager, hass = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))
    await manager.async_check_notifications(
        date(2026, 5, 20), 30, "notify.mobile_app_tel", []
    )
    called = [c.args[:2] for c in hass.services.async_call.await_args_list]
    assert ("persistent_notification", "create") in called
    assert ("notify", "mobile_app_tel") in called


@pytest.mark.asyncio
async def test_device_notification_sent_to_every_target():
    manager, hass = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))
    await manager.async_check_notifications(
        date(2026, 5, 20),
        30,
        ["notify.mobile_app_fred", "notify.mobile_app_virginie", "notify.mobile_app_fred"],
        [],
    )
    called = [c.args[:2] for c in hass.services.async_call.await_args_list]
    assert called.count(("notify", "mobile_app_fred")) == 1
    assert called.count(("notify", "mobile_app_virginie")) == 1


@pytest.mark.asyncio
async def test_one_failing_target_does_not_block_the_others():
    manager, hass = _manager()

    async def _call(domain, service, data, blocking=False):
        if service == "mobile_app_fred":
            raise RuntimeError("boom")

    hass.services.async_call = AsyncMock(side_effect=_call)
    await manager.async_set_date("", E, date(2025, 6, 10))
    assert await manager.async_check_notifications(
        date(2026, 5, 20),
        30,
        ["notify.mobile_app_fred", "notify.mobile_app_virginie"],
        [],
    ) == 1
    called = [c.args[:2] for c in hass.services.async_call.await_args_list]
    assert ("notify", "mobile_app_virginie") in called


def test_normalize_notify_targets_accepts_legacy_string_and_list():
    from custom_components.suivi_stock_pellet.obligations import normalize_notify_targets

    assert normalize_notify_targets("notify.mobile_app_tel") == ["notify.mobile_app_tel"]
    assert normalize_notify_targets(["notify.a", " notify.b ", "", None, "notify.a"]) == [
        "notify.a",
        "notify.b",
    ]
    assert normalize_notify_targets(None) == []
    assert normalize_notify_targets("") == []


@pytest.mark.asyncio
async def test_failed_channels_do_not_mark_notified():
    manager, hass = _manager(has_service=False)
    hass.services.async_call = AsyncMock(side_effect=RuntimeError("boom"))
    await manager.async_set_date("", E, date(2025, 6, 10))
    assert await manager.async_check_notifications(
        date(2026, 5, 20), 30, "notify.absent", []
    ) == 0
    assert manager._data["notified"] == {}
    # Un canal repare : la notification part au controle suivant.
    hass.services.async_call = AsyncMock()
    assert await manager.async_check_notifications(date(2026, 5, 21), 30, None, []) == 1


@pytest.mark.asyncio
async def test_missing_device_service_still_sends_persistent():
    manager, hass = _manager(has_service=False)
    await manager.async_set_date("", E, date(2025, 6, 10))
    assert await manager.async_check_notifications(
        date(2026, 5, 20), 30, "notify.absent", []
    ) == 1
    # Cible sans service dedie : traitee comme une entite notify, via
    # notify.send_message (la 1re requete est la notification persistante).
    calls = hass.services.async_call.await_args_list
    assert len(calls) == 2
    assert calls[0].args[:2] == ("persistent_notification", "create")
    assert calls[1].args[:2] == ("notify", "send_message")
    assert calls[1].args[2]["entity_id"] == "notify.absent"


# --- Service set_obligation et isolation du journal ---------------------------

class _FakeServices:
    def __init__(self):
        self.registered = {}

    def async_register(self, domain, service, handler, schema=None, supports_response=None):
        self.registered[(domain, service)] = handler

    def has_service(self, domain, service):
        return (domain, service) in self.registered

    def async_remove(self, domain, service):
        self.registered.pop((domain, service), None)


async def _setup_with_manager():
    services = _FakeServices()
    hass = SimpleNamespace(
        data={},
        state=CoreState.running,
        services=services,
        config=MagicMock(config_dir="/tmp"),
        config_entries=SimpleNamespace(
            async_forward_entry_setups=AsyncMock(),
            async_unload_platforms=AsyncMock(return_value=True),
            async_reload=AsyncMock(),
        ),
        http=MagicMock(),
    )
    entry = SimpleNamespace(
        entry_id="test-entry",
        title="Granules",
        options={},
        add_update_listener=MagicMock(return_value=lambda: None),
        async_on_unload=lambda callback: None,
    )
    journal = PelletJournal(hass, entry.entry_id)
    journal.async_load = AsyncMock()
    journal.async_prune_empty_seasons = AsyncMock()
    journal._async_save = AsyncMock()
    manager, _ = _manager()
    with (
        patch("custom_components.suivi_stock_pellet.PelletJournal", return_value=journal),
        patch("custom_components.suivi_stock_pellet.async_register_ws_api"),
        patch("custom_components.suivi_stock_pellet._async_register_card", new=AsyncMock()),
        patch(
            "custom_components.suivi_stock_pellet._async_setup_obligations",
            new=AsyncMock(return_value=manager),
        ),
        patch(
            "custom_components.suivi_stock_pellet._async_setup_nettoyage_reminder",
            new=AsyncMock(return_value=AsyncMock()),
        ),
    ):
        await async_setup_entry(hass, entry)
    return services.registered[(DOMAIN, SERVICE_SET_OBLIGATION)], manager, journal, hass


def _call(data):
    call = MagicMock()
    call.data = data
    return call


@pytest.mark.asyncio
async def test_service_sets_and_clears_date():
    handler, manager, _, _ = await _setup_with_manager()
    await handler(_call({"kind": E, "poele": "", "clear": False, "date": date(2025, 6, 10)}))
    assert manager.get_date("", E) == date(2025, 6, 10)
    await handler(_call({"kind": E, "clear": True}))
    assert manager.get_date("", E) is None


@pytest.mark.asyncio
async def test_service_requires_exactly_one_of_date_or_clear():
    handler, manager, _, _ = await _setup_with_manager()
    with pytest.raises(ServiceValidationError):
        await handler(_call({"kind": E, "clear": False}))
    with pytest.raises(ServiceValidationError):
        await handler(_call({"kind": E, "clear": True, "date": date(2025, 6, 10)}))
    manager._store.async_save.assert_not_awaited()


@pytest.mark.asyncio
async def test_service_out_of_range_date_is_validation_error():
    handler, _, _, _ = await _setup_with_manager()
    with pytest.raises(ServiceValidationError):
        await handler(_call({"kind": E, "clear": False, "date": date(1500, 1, 1)}))


@pytest.mark.asyncio
async def test_setting_obligation_never_touches_journal():
    handler, _, journal, _ = await _setup_with_manager()
    before_seasons = journal.seasons()
    await handler(_call({"kind": R, "clear": False, "date": date(2025, 6, 10)}))
    assert journal.seasons() == before_seasons
    journal._async_save.assert_not_awaited()
    assert journal.totals("2025-2026")["spent_eur"] == 0


# --- WebSocket ---------------------------------------------------------------

def test_obligations_ws_schema():
    from custom_components.suivi_stock_pellet.ws_api import _ws_get_obligations

    schema = _ws_get_obligations._ws_schema
    assert schema({"id": 1, "type": "suivi_stock_pellet/obligations"})["id"] == 1
    assert schema(
        {"id": 1, "type": "suivi_stock_pellet/obligations", "entry_id": "abc"}
    )["entry_id"] == "abc"


@pytest.mark.asyncio
async def test_obligations_ws_returns_rows_and_poeles():
    from custom_components.suivi_stock_pellet.const import OBLIGATIONS_DATA_KEY
    from custom_components.suivi_stock_pellet.ws_api import _ws_get_obligations

    manager, _ = _manager()
    await manager.async_set_date("Salon", E, date(2025, 6, 10))
    hass = MagicMock()
    hass.data = {OBLIGATIONS_DATA_KEY: {"entry": manager}}
    hass.config_entries.async_get_entry.return_value = SimpleNamespace(
        options={"poeles": ["Salon", "Cave"]}
    )
    connection = MagicMock()
    # async_response enveloppe la coroutine dans une tache : on appelle la
    # fonction d'origine.
    func = _ws_get_obligations.__wrapped__ if hasattr(_ws_get_obligations, "__wrapped__") else None
    if func is None:
        pytest.skip("handler non deballable")
    await func(hass, connection, {"id": 7})
    result = connection.send_result.call_args.args[1]
    assert result["poeles"] == ["Salon", "Cave"]
    assert len(result["rows"]) == 4


@pytest.mark.asyncio
async def test_obligations_ws_not_found_without_setup():
    from custom_components.suivi_stock_pellet.ws_api import _ws_get_obligations

    hass = MagicMock()
    hass.data = {}
    connection = MagicMock()
    func = getattr(_ws_get_obligations, "__wrapped__", None)
    if func is None:
        pytest.skip("handler non deballable")
    await func(hass, connection, {"id": 1})
    connection.send_error.assert_called_once()


# --- Changement de la liste des poeles ---------------------------------------

@pytest.mark.asyncio
async def test_one_to_two_poeles_moves_dates_to_first():
    manager, _ = _manager()
    await manager.async_sync_poeles([])
    await manager.async_set_date("", E, date(2025, 6, 10))
    await manager.async_check_notifications(date(2026, 5, 20), 30, None, [])
    await manager.async_sync_poeles(["Salon", "Cave"])
    assert manager.get_date("Salon", E) == date(2025, 6, 10)
    assert manager.get_date("", E) is None
    assert manager.get_date("Cave", E) is None
    # Le marqueur suit : pas de seconde notification.
    assert await manager.async_check_notifications(
        date(2026, 5, 21), 30, None, ["Salon", "Cave"]
    ) == 0


@pytest.mark.asyncio
async def test_rename_follows_dates():
    manager, _ = _manager()
    await manager.async_sync_poeles(["Salon", "Cave"])
    await manager.async_set_date("Cave", R, date(2025, 10, 1))
    await manager.async_sync_poeles(["Salon", "Garage"])
    assert manager.get_date("Garage", R) == date(2025, 10, 1)
    assert manager.get_date("Cave", R) is None


@pytest.mark.asyncio
async def test_first_run_and_unchanged_list_move_nothing():
    manager, _ = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))
    await manager.async_sync_poeles(["Salon", "Cave"])  # snapshot absent
    assert manager.get_date("", E) == date(2025, 6, 10)
    await manager.async_sync_poeles(["Salon", "Cave"])
    assert manager.get_date("", E) == date(2025, 6, 10)


# --- Entreprise, note, cout : informations indicatives ------------------------

@pytest.mark.asyncio
async def test_details_stored_and_returned_in_rows():
    manager, _ = _manager()
    await manager.async_set_date(
        "", R, date(2025, 6, 10), {"company": " Ramoneur Dupont ", "note": "RAS", "cost": "85.5"}
    )
    row = [r for r in manager.rows(date(2026, 1, 1), []) if r["kind"] == R][0]
    assert (row["company"], row["note"], row["cost"]) == ("Ramoneur Dupont", "RAS", 85.5)
    other = [r for r in manager.rows(date(2026, 1, 1), []) if r["kind"] == E][0]
    assert (other["company"], other["note"], other["cost"]) == ("", "", None)


@pytest.mark.asyncio
async def test_details_never_change_due_date_state_or_notification():
    manager, hass = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10), {"cost": 120, "company": "X"})
    plain, _ = _manager()
    await plain.async_set_date("", E, date(2025, 6, 10))
    today = date(2026, 5, 20)
    a = [r for r in manager.rows(today, []) if r["kind"] == E][0]
    b = [r for r in plain.rows(today, []) if r["kind"] == E][0]
    for key in ("date", "next_due", "state", "days_left"):
        assert a[key] == b[key]
    assert await manager.async_check_notifications(today, 30, None, []) == 1


@pytest.mark.asyncio
async def test_details_do_not_touch_journal_totals():
    handler, _, journal, _ = await _setup_with_manager()
    await handler(_call({"kind": E, "clear": False, "date": date(2025, 6, 10),
                         "cost": 99.0, "company": "X", "note": "n"}))
    journal._async_save.assert_not_awaited()
    assert journal.totals("2025-2026")["spent_eur"] == 0


@pytest.mark.asyncio
async def test_missing_detail_keys_are_kept_and_empty_values_clear():
    manager, _ = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10), {"company": "A", "cost": 10})
    await manager.async_set_date("", E, date(2025, 6, 10), {"note": "n"})
    assert manager.get_details("", E) == {"company": "A", "note": "n", "cost": 10.0}
    await manager.async_set_date("", E, date(2025, 6, 10), {"company": "", "cost": None})
    assert manager.get_details("", E) == {"company": "", "note": "n", "cost": None}


@pytest.mark.asyncio
async def test_clearing_date_clears_details():
    manager, _ = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10), {"company": "A", "cost": 10})
    await manager.async_set_date("", E, None)
    assert manager.get_details("", E) == {"company": "", "note": "", "cost": None}


@pytest.mark.asyncio
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -1, "abc", 10**9])
async def test_invalid_cost_rejected(bad):
    manager, _ = _manager()
    with pytest.raises(ValueError):
        await manager.async_set_date("", E, date(2025, 6, 10), {"cost": bad})
    assert manager.get_date("", E) is None
    manager._store.async_save.assert_not_awaited()


@pytest.mark.asyncio
async def test_too_long_text_rejected():
    manager, _ = _manager()
    with pytest.raises(ValueError):
        await manager.async_set_date("", E, date(2025, 6, 10), {"note": "x" * 201})


@pytest.mark.asyncio
async def test_saving_details_with_same_date_does_not_renotify():
    manager, hass = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10))
    assert await manager.async_check_notifications(date(2026, 5, 20), 30, None, []) == 1
    await manager.async_set_date("", E, date(2025, 6, 10), {"company": "A", "cost": 5})
    assert await manager.async_check_notifications(date(2026, 5, 21), 30, None, []) == 0


@pytest.mark.asyncio
async def test_details_follow_poele_migration():
    manager, _ = _manager()
    await manager.async_sync_poeles([])
    await manager.async_set_date("", E, date(2025, 6, 10), {"company": "A", "cost": 5})
    await manager.async_sync_poeles(["Salon", "Cave"])
    assert manager.get_details("Salon", E)["company"] == "A"
    assert manager.get_details("", E)["company"] == ""


@pytest.mark.asyncio
async def test_load_ignores_corrupted_details():
    manager, _ = _manager()
    manager._store.async_load = AsyncMock(return_value={
        "dates": {"": {"entretien": "2025-06-10"}},
        "details": {"": {"entretien": {"company": "A", "cost": "nan", "note": "ok"},
                         "ramonage": {"cost": 5}, "x": {"company": "B"}},
                    "Cave": "oops"},
    })
    await manager.async_load()
    assert manager.get_details("", E) == {"company": "", "note": "", "cost": None}
    assert manager.get_details("", R)["cost"] == 5.0


@pytest.mark.asyncio
async def test_service_rejects_details_with_clear():
    handler, manager, _, _ = await _setup_with_manager()
    with pytest.raises(ServiceValidationError):
        await handler(_call({"kind": E, "clear": True, "company": "A"}))
    manager._store.async_save.assert_not_awaited()


@pytest.mark.asyncio
async def test_service_invalid_cost_is_validation_error():
    handler, _, _, _ = await _setup_with_manager()
    with pytest.raises(ServiceValidationError):
        await handler(_call({"kind": E, "clear": False, "date": date(2025, 6, 10),
                             "cost": float("nan")}))


# --- Prix inclus dans l'autre intervention (meme entreprise, prix global) ---


@pytest.mark.asyncio
async def test_cost_included_stored_and_exposed_in_rows():
    manager, _ = _manager()
    await manager.async_set_date("", E, date(2025, 6, 10), {"company": "Dupont", "cost": 120})
    await manager.async_set_date(
        "", R, date(2025, 6, 10),
        {"company": "Dupont", "cost": 50, "cost_included": True},
    )
    rows = {r["kind"]: r for r in manager.rows(date(2026, 1, 1), [])}
    assert rows[E]["cost"] == 120.0 and rows[E]["cost_included"] is False
    # Prix inclus : aucun prix propre, meme si un prix est envoye.
    assert rows[R]["cost"] is None and rows[R]["cost_included"] is True
    assert rows[R]["company"] == "Dupont"


@pytest.mark.asyncio
async def test_cost_included_can_be_unticked_and_price_restored():
    manager, _ = _manager()
    await manager.async_set_date("", R, date(2025, 6, 10), {"cost_included": True})
    assert manager.get_cost_included("", R) is True
    await manager.async_set_date(
        "", R, date(2025, 6, 10), {"cost_included": False, "cost": 60}
    )
    assert manager.get_cost_included("", R) is False
    assert manager.get_details("", R)["cost"] == 60.0


@pytest.mark.asyncio
async def test_cost_included_untouched_when_key_absent_and_cleared_with_date():
    manager, _ = _manager()
    await manager.async_set_date("", R, date(2025, 6, 10), {"cost_included": True})
    await manager.async_set_date("", R, date(2025, 6, 10), {"note": "RAS"})
    assert manager.get_cost_included("", R) is True
    await manager.async_set_date("", R, None)
    assert manager.get_cost_included("", R) is False


@pytest.mark.asyncio
async def test_cost_included_must_be_boolean():
    manager, _ = _manager()
    with pytest.raises(ValueError):
        await manager.async_set_date("", R, date(2025, 6, 10), {"cost_included": "oui"})


@pytest.mark.asyncio
async def test_cost_included_survives_reload_and_zero_cost_still_kept():
    manager, _ = _manager()
    manager._store.async_load = AsyncMock(return_value={
        "dates": {"": {"entretien": "2025-06-10", "ramonage": "2025-06-10"}},
        "details": {"": {"entretien": {"cost": 0},
                         "ramonage": {"cost_included": True, "company": "A"}}},
    })
    await manager.async_load()
    assert manager.get_cost_included("", R) is True
    assert manager.get_details("", R)["company"] == "A"
    assert manager.get_details("", E)["cost"] == 0.0
    assert manager.get_cost_included("", E) is False


@pytest.mark.asyncio
async def test_service_accepts_cost_included():
    handler, manager, _, _ = await _setup_with_manager()
    await handler(_call({"kind": R, "clear": False, "date": date(2025, 6, 10),
                         "company": "Dupont", "cost_included": True}))
    assert manager.get_cost_included("", R) is True
