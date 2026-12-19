"""Tests structurels de la section "Obligation annuelle" de la carte.

Comme test_card_js_nettoyage.py : le JS n'est pas execute (pas de jsdom
ici), on verifie par lecture de la source que les elements voulus sont
presents. Un rendu reel dans Home Assistant reste a verifier a l'oeil.
"""
from __future__ import annotations

import re
from pathlib import Path

CARD_JS = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "suivi_stock_pellet"
    / "www"
    / "suivi-stock-pellet-card.js"
).read_text(encoding="utf-8")


def test_show_obligation_is_hidden_by_default():
    default_block = CARD_JS.split("var DEFAULT_CONFIG = {", 1)[1].split("};", 1)[0]
    assert re.search(r"show_obligation:\s*false", default_block)


def test_show_obligation_is_toggleable_in_editor():
    assert 'key: "show_obligation"' in CARD_JS
    assert '"show_obligation"]' in CARD_JS  # present dans un TOGGLE_GROUPS


def test_section_only_built_when_enabled():
    assert "if (cfg.show_obligation) {" in CARD_JS
    assert "els.obligation = obligationSection;" in CARD_JS


def test_section_title_spelling():
    assert 'titleText.textContent = "Obligation annuelle";' in CARD_JS


def test_both_obligation_rows_use_backend_labels_and_kinds():
    assert 'row.kind === "ramonage"' in CARD_JS
    assert "row.label" in CARD_JS


def test_colors_green_orange_red():
    assert "ok: COLORS.green, soon: COLORS.amber, overdue: COLORS.red" in CARD_JS


def test_card_uses_dedicated_websocket_and_service_only():
    assert '"suivi_stock_pellet/obligations"' in CARD_JS
    assert '"set_obligation"' in CARD_JS
    block = CARD_JS.split("_buildObligationEditor(row) {", 1)[1].split("_applySeasonData(result) {", 1)[0]
    # Aucun cout, aucune saisie d'historique depuis cette section.
    for forbidden in ("log_entretien", "log_maintenance", "price_eur", "log_nettoyage"):
        assert forbidden not in block


def test_dedicated_card_shows_only_its_poele():
    assert "r.poele === cfg.poele" in CARD_JS
    assert "poeles.length >= 2" in CARD_JS


def test_clear_and_save_actions_present():
    assert "clear: true" in CARD_JS
    assert 'save.textContent = "Enregistrer";' in CARD_JS
    assert 'clear.textContent = "Effacer";' in CARD_JS


def test_editor_has_company_note_cost_and_annotation():
    block = CARD_JS.split("_buildObligationEditor(row) {", 1)[1].split("_applySeasonData(result) {", 1)[0]
    assert "Entreprise (facultatif)" in block
    assert "Note (facultatif)" in block
    assert "Coût en € (facultatif)" in block
    assert "n'entrent dans aucun calcul" in block
    assert "company: companyInput.value" in block


def test_obligation_title_toggles_section_and_remembers_choice():
    # Le titre est cliquable (souris et clavier) et masque / affiche le corps.
    assert 'body.className = "obligation-body"' in CARD_JS
    assert 'title.addEventListener("click", toggleSection)' in CARD_JS
    assert ".obligation-body.collapsed { display: none; }" in CARD_JS
    assert "suivi_stock_pellet_obligation_collapsed" in CARD_JS


def test_editor_has_cost_included_checkbox_and_row_display():
    """Case « prix inclus » : envoyee au service, affichee « prix inclus »."""
    # Ligne « prix inclus » : case = liberer ; pas de prix propre.
    assert "cost_included: isIncludedRow && includedInput.checked" in CARD_JS
    assert 'info.push("prix inclus")' in CARD_JS
    assert "var blocked = isIncludedRow && includedInput.checked;" in CARD_JS
    # Ligne qui porte le prix : la case marque l'AUTRE ligne « prix inclus »
    # (meme entreprise, sans prix propre) ou la libere si decochee.
    assert "followups.push({" in CARD_JS
    assert "cost_included: true" in CARD_JS
    assert "cost_included: false" in CARD_JS
    # La date de l'autre intervention n'est jamais supposee identique :
    # si elle n'en a pas, un champ dedie la demande explicitement.
    assert "date: otherRow.date || (otherDateInput && otherDateInput.value)" in CARD_JS
    assert "otherDateInput.value = input.value" in CARD_JS
    assert "otherRow.date || input.value" not in CARD_JS


def test_cost_included_checkbox_is_before_text_and_larger():
    """Case a gauche du texte (flex), plus grande, texte non capitalise."""
    assert 'includedLabel.className = "obligation-check"' in CARD_JS
    assert ".form .obligation-check { display: flex;" in CARD_JS
    assert "text-transform: none" in CARD_JS
    assert "width: 24px; height: 24px" in CARD_JS


def test_cost_included_hint_on_its_own_line():
    """Precision sous le texte principal, sans parentheses."""
    assert 'includedHint.className = "obligation-check-hint"' in CARD_JS
    assert ".form .obligation-check-hint { display: block;" in CARD_JS
    assert "(décocher pour saisir un prix ici)" not in CARD_JS
