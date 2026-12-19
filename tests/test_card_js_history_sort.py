"""Tri par date de l'historique (affichage seulement).

Le bloc de tri est extrait du source reel de la carte et execute avec Node
sur des donnees de test : on verifie l'ordre affiche ET que l'index
d'origine (envoye pour modifier/supprimer) reste celui de la saisie.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

CARD_JS = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "suivi_stock_pellet"
    / "www"
    / "suivi-stock-pellet-card.js"
).read_text(encoding="utf-8")

START = "var recent = indexed.slice().sort(function (a, b) {"
END = "}).reverse();"


def _sort_block() -> str:
    start = CARD_JS.index(START)
    end = CARD_JS.index(END, start) + len(END)
    return CARD_JS[start:end]


def _run(entries: list[dict]) -> list[list]:
    script = (
        "var entries = " + json.dumps(entries) + ";\n"
        "var indexed = entries.map(function (entry, idx) {"
        " return { entry: entry, index: (entry.__journalIndex !== undefined"
        " ? entry.__journalIndex : idx) }; });\n"
        + _sort_block()
        + "\nconsole.log(JSON.stringify(recent.map(function (i)"
        " { return [i.entry.date, i.entry.type, i.index]; })));"
    )
    out = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, check=True
    )
    return json.loads(out.stdout)


def test_history_sorted_by_date_newest_first_with_original_index():
    """Cas signale : nettoyage du 17/12 saisi apres une conso du 18/12."""
    if shutil.which("node") is None:
        pytest.skip("node indisponible")
    entries = [
        {"date": "2026-12-15", "type": "consumption"},
        {"date": "2026-12-18", "type": "consumption"},
        {"date": "2026-12-17", "type": "nettoyage"},  # saisi en dernier
    ]
    assert _run(entries) == [
        ["2026-12-18", "consumption", 1],
        ["2026-12-17", "nettoyage", 2],
        ["2026-12-15", "consumption", 0],
    ]


def test_same_date_keeps_entry_order_as_before():
    """A date egale : meme ordre qu'avant (derniere saisie en haut)."""
    if shutil.which("node") is None:
        pytest.skip("node indisponible")
    entries = [
        {"date": "2026-12-17", "type": "purchase"},
        {"date": "2026-12-17", "type": "consumption"},
    ]
    assert [r[2] for r in _run(entries)] == [1, 0]


def test_journal_index_from_filtered_list_is_preserved():
    """Avec filtre par poele, __journalIndex (index reel du journal) prime."""
    if shutil.which("node") is None:
        pytest.skip("node indisponible")
    entries = [
        {"date": "2026-12-18", "type": "consumption", "__journalIndex": 5},
        {"date": "2026-12-10", "type": "consumption", "__journalIndex": 2},
        {"date": "2026-12-14", "type": "nettoyage", "__journalIndex": 7},
    ]
    assert [r[2] for r in _run(entries)] == [5, 7, 2]


def test_storage_order_untouched():
    """Le journal n'est pas trie : aucun tri cote stockage."""
    src = (
        Path(__file__).resolve().parents[1]
        / "custom_components"
        / "suivi_stock_pellet"
        / "journal.py"
    ).read_text(encoding="utf-8")
    assert "def entries(self, season: str)" in src
    assert 'return list(self._data.get("seasons", {}).get(season, {}).get("entries", []))' in src
