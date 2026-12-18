"""Commande WebSocket, options et carte du rappel de nettoyage.

Comme test_card_js_obligation.py : le JS n'est pas execute, on verifie par
lecture de la source. Un rendu reel dans Home Assistant reste a verifier.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import voluptuous as vol

from custom_components.suivi_stock_pellet.config_flow import _details_schema
from custom_components.suivi_stock_pellet.const import (
    CONF_NETTOYAGE_REMINDER_BAGS,
    CONF_NETTOYAGE_REMINDER_DAYS,
)
from custom_components.suivi_stock_pellet.ws_api import _ws_get_nettoyage_reminder

BASE = Path(__file__).resolve().parents[1] / "custom_components" / "suivi_stock_pellet"
CARD_JS = (BASE / "www" / "suivi-stock-pellet-card.js").read_text(encoding="utf-8")


def test_ws_schema_accepts_message_and_entry_id():
    schema = _ws_get_nettoyage_reminder._ws_schema
    msg = {"id": 1, "type": "suivi_stock_pellet/nettoyage_reminder"}
    assert schema(msg)["type"] == "suivi_stock_pellet/nettoyage_reminder"
    assert schema({**msg, "entry_id": "abc"})["entry_id"] == "abc"
    with pytest.raises(vol.Invalid):
        schema({**msg, "entry_id": 123})


def _schema(**kwargs):
    return _details_schema(
        display_unit="bag", bag_price=5.0, price_per_kg=0.33, calorific_value=4.8,
        season_start_month=9, default_bag_qty=1, with_obligation=True, **kwargs
    )


def test_options_default_to_disabled():
    data = _schema()({"bag_price": 5.0})
    assert data[CONF_NETTOYAGE_REMINDER_BAGS] == 0
    assert data[CONF_NETTOYAGE_REMINDER_DAYS] == 0


def test_options_accept_thresholds_and_reject_negative():
    ok = _schema()({
        "bag_price": 5.0,
        CONF_NETTOYAGE_REMINDER_BAGS: 2.5,
        CONF_NETTOYAGE_REMINDER_DAYS: 14,
    })
    assert ok[CONF_NETTOYAGE_REMINDER_BAGS] == 2.5
    assert ok[CONF_NETTOYAGE_REMINDER_DAYS] == 14
    with pytest.raises(vol.Invalid):
        _schema()({"bag_price": 5.0, CONF_NETTOYAGE_REMINDER_BAGS: -1})
    with pytest.raises(vol.Invalid):
        _schema()({"bag_price": 5.0, CONF_NETTOYAGE_REMINDER_DAYS: -3})


def test_options_absent_at_initial_setup():
    # Comme l'obligation annuelle : proposes uniquement dans les options.
    schema = _details_schema(
        display_unit="bag", bag_price=5.0, price_per_kg=0.33, calorific_value=4.8,
        season_start_month=9, default_bag_qty=1,
    )
    keys = {str(k) for k in schema.schema}
    assert CONF_NETTOYAGE_REMINDER_BAGS not in keys


def test_card_reads_reminder_through_dedicated_ws_command():
    assert '"suivi_stock_pellet/nettoyage_reminder"' in CARD_JS
    assert "_renderNettoyageReminder" in CARD_JS


def test_card_badge_hidden_unless_due():
    assert ".nettoyage-reminder { display: none;" in CARD_JS
    assert 'filter(function (st) { return st && st.due; })' in CARD_JS


def test_card_refreshes_after_own_and_other_card_changes():
    own = CARD_JS.split("_broadcastDataChanged() {", 1)[1][:400]
    assert "_refreshNettoyageReminder(true)" in own
    listener = CARD_JS.split('"suivi_stock_pellet_data_changed", function', 1)[1][:700]
    assert "_refreshNettoyageReminder(true)" in listener


def test_card_text_uses_textcontent_not_innerhtml():
    block = CARD_JS.split("_renderNettoyageReminder(list) {", 1)[1].split(
        "_refreshObligations(force) {", 1
    )[0]
    assert "innerHTML" not in block


def test_card_badge_element_is_in_els_literal_not_assigned_before_it_exists():
    # Regression : `els.nettoyageReminder = ...` placé avant `var els = {`
    # faisait planter la carte (TypeError) et laissait le tableau de bord vide.
    assert "els.nettoyageReminder =" not in CARD_JS
    literal = CARD_JS.split("var els = {", 1)[1][:200]
    assert "nettoyageReminder: nettoyageReminder" in literal
    created = CARD_JS.index('var nettoyageReminder = document.createElement("div")')
    assert created < CARD_JS.index("var els = {")


def test_card_badge_sits_just_above_the_action_buttons():
    needle = "actionsWrap.appendChild(nettoyageReminder);\n        actionsWrap.appendChild(actionsRow1);"
    assert needle in CARD_JS
