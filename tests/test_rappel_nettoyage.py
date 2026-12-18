"""Tests du rappel de nettoyage courant (optionnel, desactive par defaut).

Le rappel ne fait que LIRE le journal : un nettoyage reste un evenement date
sans cout ni quantite. Les scenarios couvrent le calcul par poele, les
seuils (sacs / jours), le rearmement apres un nouveau nettoyage, la
notification unique par cycle, la persistance du marqueur, et l'absence totale
d'effet quand le rappel est desactive.
"""
from __future__ import annotations

import asyncio
from datetime import date
from unittest.mock import AsyncMock, MagicMock

from custom_components.suivi_stock_pellet.journal import PelletJournal
from custom_components.suivi_stock_pellet.rappel_nettoyage import (
    NettoyageReminder,
    clean_threshold,
    compute_status,
    reminder_enabled,
    statuses,
)

SEASON = "2025-2026"
TODAY = date(2025, 12, 20)


def run(coro):
    return asyncio.run(coro)


def _journal(*items) -> PelletJournal:
    """items : (type, date, qty_bags, poele)."""
    journal = PelletJournal(MagicMock(), "test_entry")
    journal._async_save = AsyncMock()
    for kind, day, qty, poele in items:
        run(journal.async_add_entry(
            SEASON, kind, qty, day, bag_weight_kg=15.0, poele=poele
        ))
    return journal


def _cons(day, qty=1, poele=None):
    return ("consumption", day, qty, poele)


def _clean(day, poele=None):
    return ("nettoyage", day, None, poele)


def _reminder():
    hass = MagicMock()
    hass.services.async_call = AsyncMock()
    hass.services.has_service = MagicMock(return_value=True)
    reminder = NettoyageReminder(hass, "entry")
    reminder._store = MagicMock()
    reminder._store.async_save = AsyncMock()
    reminder._store.async_load = AsyncMock(return_value=None)
    return reminder, hass


# --- seuils -------------------------------------------------------------


def test_disabled_by_default_values():
    assert not reminder_enabled(0, 0)
    assert not reminder_enabled(None, "abc")
    assert reminder_enabled(3, 0)
    assert reminder_enabled(0, 7)


def test_clean_threshold_rejects_nan_inf_negative():
    for bad in (float("nan"), float("inf"), -1, "x", None):
        assert clean_threshold(bad) == 0.0
    assert clean_threshold("2.5") == 2.5


def test_disabled_returns_no_status_and_sends_nothing():
    journal = _journal(_clean("2025-10-01"), _cons("2025-10-05", 10))
    assert statuses(journal, [], TODAY, 0, 0) == []
    reminder, hass = _reminder()
    sent = run(reminder.async_check(journal, [], TODAY, 0, 0, "notify.mobile"))
    assert sent == 0
    hass.services.async_call.assert_not_called()


# --- calcul -------------------------------------------------------------


def test_no_nettoyage_recorded_means_no_alert():
    journal = _journal(_cons("2025-10-05", 20))
    st = compute_status(journal, "", TODAY, 3, 7, False)
    assert st["last_clean"] is None and st["due"] is False


def test_bags_threshold_reached():
    journal = _journal(
        _clean("2025-10-01"), _cons("2025-10-02", 1), _cons("2025-10-03", 2)
    )
    st = compute_status(journal, "", TODAY, 3, 0, False)
    assert st["bags_since"] == 3.0
    assert st["due"] is True and st["reason"] == "bags"


def test_bags_below_threshold_not_due():
    journal = _journal(_clean("2025-12-19"), _cons("2025-12-20", 2))
    st = compute_status(journal, "", TODAY, 3, 0, False)
    assert st["due"] is False


def test_days_threshold_reached():
    journal = _journal(_clean("2025-12-10"))
    st = compute_status(journal, "", TODAY, 0, 10, False)
    assert st["days_since"] == 10
    assert st["due"] is True and st["reason"] == "days"


def test_first_threshold_reached_wins():
    journal = _journal(_clean("2025-12-01"), _cons("2025-12-02", 5))
    st = compute_status(journal, "", TODAY, 3, 10, False)
    assert st["reason"] == "bags"


def test_same_day_consumption_counts_as_before_cleaning():
    journal = _journal(_cons("2025-12-01", 9), _clean("2025-12-01"))
    st = compute_status(journal, "", TODAY, 3, 0, False)
    assert st["bags_since"] == 0.0 and st["due"] is False


def test_new_nettoyage_resets_counter():
    journal = _journal(
        _clean("2025-10-01"), _cons("2025-10-02", 5), _clean("2025-10-03")
    )
    st = compute_status(journal, "", TODAY, 3, 0, False)
    assert st["bags_since"] == 0.0 and st["due"] is False
    assert st["last_clean"] == "2025-10-03"


def test_counter_crosses_seasons():
    journal = PelletJournal(MagicMock(), "test_entry")
    journal._async_save = AsyncMock()
    run(journal.async_add_entry("2024-2025", "nettoyage", None, "2025-04-20"))
    run(journal.async_add_entry(
        "2025-2026", "consumption", 4, "2025-10-05", bag_weight_kg=15.0
    ))
    st = compute_status(journal, "", TODAY, 3, 0, False)
    assert st["last_clean"] == "2025-04-20" and st["bags_since"] == 4.0


def test_kg_entries_converted_to_bags():
    journal = PelletJournal(MagicMock(), "test_entry")
    journal._async_save = AsyncMock()
    run(journal.async_add_entry(SEASON, "nettoyage", None, "2025-10-01"))
    run(journal.async_add_entry(
        SEASON, "consumption", None, "2025-10-02", unit="kg", qty_kg=30.0
    ))
    st = compute_status(journal, "", TODAY, 3, 0, False, 15.0)
    assert st["kg_since"] == 30.0 and st["bags_since"] == 2.0


# --- plusieurs poeles ---------------------------------------------------


def test_cleaning_one_stove_does_not_reset_the_other():
    journal = _journal(
        _clean("2025-10-01", "Salon"),
        _cons("2025-10-02", 2, "Salon"),
        _cons("2025-10-02", 4, "Cuisine"),
        _clean("2025-10-03", "Salon"),
    )
    salon = compute_status(journal, "Salon", TODAY, 3, 0, True)
    cuisine = compute_status(journal, "Cuisine", TODAY, 3, 0, True)
    assert salon["bags_since"] == 0.0 and salon["due"] is False
    assert cuisine["last_clean"] is None and cuisine["due"] is False


def test_each_stove_counts_only_its_own_consumption():
    journal = _journal(
        _clean("2025-10-01", "Salon"),
        _clean("2025-10-01", "Cuisine"),
        _cons("2025-10-02", 4, "Salon"),
        _cons("2025-10-02", 1, "Cuisine"),
        _cons("2025-10-02", 9, None),
    )
    salon = compute_status(journal, "Salon", TODAY, 3, 0, True)
    cuisine = compute_status(journal, "Cuisine", TODAY, 3, 0, True)
    assert salon["bags_since"] == 4.0 and salon["due"] is True
    assert cuisine["bags_since"] == 1.0 and cuisine["due"] is False


def test_untagged_nettoyage_counts_for_every_stove():
    journal = _journal(_clean("2025-10-01"), _cons("2025-10-02", 5, "Salon"))
    salon = compute_status(journal, "Salon", TODAY, 3, 0, True)
    cuisine = compute_status(journal, "Cuisine", TODAY, 3, 0, True)
    assert salon["last_clean"] == cuisine["last_clean"] == "2025-10-01"
    assert salon["due"] is True and cuisine["due"] is False


def test_single_stove_has_one_unnamed_status():
    journal = _journal(_clean("2025-10-01"), _cons("2025-10-02", 3))
    assert [s["poele"] for s in statuses(journal, [], TODAY, 3, 0)] == [""]
    assert [s["poele"] for s in statuses(journal, ["Seul"], TODAY, 3, 0)] == [""]
    both = statuses(journal, ["A", "B"], TODAY, 3, 0)
    assert [s["poele"] for s in both] == ["A", "B"]


def test_reminder_never_modifies_journal():
    journal = _journal(_clean("2025-10-01"), _cons("2025-10-02", 5))
    before = [dict(e) for e in journal.entries(SEASON)]
    journal._async_save.reset_mock()
    statuses(journal, ["A", "B"], TODAY, 3, 5)
    assert [dict(e) for e in journal.entries(SEASON)] == before
    journal._async_save.assert_not_called()


# --- notification -------------------------------------------------------


def test_notifies_once_per_cycle_then_rearms():
    journal = _journal(_clean("2025-10-01"), _cons("2025-10-02", 5))
    reminder, hass = _reminder()
    assert run(reminder.async_check(journal, [], TODAY, 3, 0, None)) == 1
    assert run(reminder.async_check(journal, [], TODAY, 3, 0, None)) == 0
    assert hass.services.async_call.await_count == 1
    # Nouveau nettoyage puis nouveau cycle : une nouvelle notification.
    run(journal.async_add_entry(SEASON, "nettoyage", None, "2025-12-01"))
    assert run(reminder.async_check(journal, [], TODAY, 3, 0, None)) == 0
    run(journal.async_add_entry(
        SEASON, "consumption", 4, "2025-12-05", bag_weight_kg=15.0
    ))
    assert run(reminder.async_check(journal, [], TODAY, 3, 0, None)) == 1


def test_marker_persisted_and_reloaded():
    journal = _journal(_clean("2025-10-01"), _cons("2025-10-02", 5))
    reminder, hass = _reminder()
    run(reminder.async_check(journal, [], TODAY, 3, 0, None))
    saved = reminder._store.async_save.await_args.args[0]
    assert saved == {"notified": {"": "2025-10-01"}}
    again, hass2 = _reminder()
    again._store.async_load = AsyncMock(return_value=saved)
    run(again.async_load())
    # Apres redemarrage : rien de nouveau a notifier (compteur = 0) ...
    assert run(again.async_check(journal, [], TODAY, 3, 0, "notify.x")) == 0
    # ... mais la notification persistante (perdue au redemarrage) est
    # recreee, une seule fois, et SANS renvoyer de notification appareil.
    calls = [c.args[:2] for c in hass2.services.async_call.await_args_list]
    assert calls == [("persistent_notification", "create")]
    run(again.async_check(journal, [], TODAY, 3, 0, "notify.x"))
    assert hass2.services.async_call.await_count == 1


def test_restart_does_not_recreate_notification_when_no_longer_due():
    journal = _journal(_clean("2025-10-01"), _cons("2025-10-02", 5))
    reminder, _ = _reminder()
    run(reminder.async_check(journal, [], TODAY, 3, 0, None))
    saved = reminder._store.async_save.await_args.args[0]
    run(journal.async_add_entry(SEASON, "nettoyage", None, "2025-12-19"))
    again, hass2 = _reminder()
    again._store.async_load = AsyncMock(return_value=saved)
    run(again.async_load())
    run(again.async_check(journal, [], TODAY, 3, 0, None))
    hass2.services.async_call.assert_not_called()


def test_recreated_notification_failure_is_retried_next_check():
    journal = _journal(_clean("2025-10-01"), _cons("2025-10-02", 5))
    reminder, _ = _reminder()
    run(reminder.async_check(journal, [], TODAY, 3, 0, None))
    saved = reminder._store.async_save.await_args.args[0]
    again, hass2 = _reminder()
    again._store.async_load = AsyncMock(return_value=saved)
    run(again.async_load())
    hass2.services.async_call = AsyncMock(side_effect=RuntimeError("down"))
    run(again.async_check(journal, [], TODAY, 3, 0, None))
    hass2.services.async_call = AsyncMock()
    run(again.async_check(journal, [], TODAY, 3, 0, None))
    assert hass2.services.async_call.await_count == 1


def test_each_stove_notified_separately():
    journal = _journal(
        _clean("2025-10-01", "A"), _clean("2025-10-01", "B"),
        _cons("2025-10-02", 5, "A"), _cons("2025-10-02", 5, "B"),
    )
    reminder, _ = _reminder()
    assert run(reminder.async_check(journal, ["A", "B"], TODAY, 3, 0, None)) == 2


def test_device_targets_receive_the_message():
    journal = _journal(_clean("2025-10-01"), _cons("2025-10-02", 5))
    reminder, hass = _reminder()
    run(reminder.async_check(
        journal, [], TODAY, 3, 0, ["notify.mobile_app_x", "notify.mobile_app_y"]
    ))
    domains = [c.args[:2] for c in hass.services.async_call.await_args_list]
    assert ("persistent_notification", "create") in domains
    assert ("notify", "mobile_app_x") in domains
    assert ("notify", "mobile_app_y") in domains


def test_failure_of_a_target_is_logged_not_raised_and_keeps_other_channels():
    journal = _journal(_clean("2025-10-01"), _cons("2025-10-02", 5))
    reminder, hass = _reminder()

    async def _call(domain, service, data, blocking=False):
        if domain == "notify":
            raise RuntimeError("boom")

    hass.services.async_call = AsyncMock(side_effect=_call)
    assert run(reminder.async_check(journal, [], TODAY, 3, 0, "notify.x")) == 1


def test_not_marked_when_every_channel_fails():
    journal = _journal(_clean("2025-10-01"), _cons("2025-10-02", 5))
    reminder, hass = _reminder()
    hass.services.async_call = AsyncMock(side_effect=RuntimeError("down"))
    assert run(reminder.async_check(journal, [], TODAY, 3, 0, None)) == 0
    hass.services.async_call = AsyncMock()
    assert run(reminder.async_check(journal, [], TODAY, 3, 0, None)) == 1


def test_message_mentions_stove_and_reason():
    msg = NettoyageReminder.message(
        {"poele": "Salon", "reason": "bags", "bags_since": 3.0, "days_since": 4}
    )
    assert "Salon" in msg and "3 sac" in msg
    msg = NettoyageReminder.message(
        {"poele": "", "reason": "days", "bags_since": 0.0, "days_since": 12}
    )
    assert "12 jour" in msg
