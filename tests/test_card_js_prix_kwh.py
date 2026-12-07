"""Tests structurels de la section "Prix du kWh" de la carte Lovelace.

Comme test_card_js_nettoyage.py : pas de moteur JS dans la CI, ces tests
lisent la source de la carte et verifient que les constructions attendues
sont presentes. Le rendu reel a ete verifie a part avec jsdom (section sous
le calendrier, valeur, repli "--", option desactivee = carte inchangee).
"""
from __future__ import annotations

from pathlib import Path

CARD_JS = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "suivi_stock_pellet"
    / "www"
    / "suivi-stock-pellet-card.js"
).read_text(encoding="utf-8")


def test_price_sensor_key_matches_the_sensor_key():
    # sensor.py : _BasePelletSensor(entry, journal, "prix_kwh", ...)
    assert 'prix_kwh: "prix_kwh"' in CARD_JS
    sensor_py = (
        Path(__file__).resolve().parents[1]
        / "custom_components"
        / "suivi_stock_pellet"
        / "sensor.py"
    ).read_text(encoding="utf-8")
    assert '"prix_kwh", "Prix du kWh"' in sensor_py


def test_option_is_on_by_default_and_listed_in_the_editor():
    assert "show_energy_price: true," in CARD_JS
    assert 'key: "show_energy_price"' in CARD_JS
    assert '"show_calendar", "show_energy_price"' in CARD_JS


def test_section_is_built_after_the_calendar_and_gated_by_option():
    calendar_end = CARD_JS.index("bottomWrap.appendChild(calSection);")
    price_start = CARD_JS.index("if (cfg.show_energy_price) {")
    assert price_start > calendar_end
    assert "bottomWrap.appendChild(priceSection);" in CARD_JS


def test_render_falls_back_to_dashes_when_sensor_missing_or_unavailable():
    assert "findEntity(hass, KEYS.prix_kwh)" in CARD_JS
    assert 'isNaN(prixNum) ? "--"' in CARD_JS
    assert "introuvable" in CARD_JS
