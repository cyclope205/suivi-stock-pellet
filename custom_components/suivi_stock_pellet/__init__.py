"""The Suivi Stock Pellet integration."""
from __future__ import annotations

import csv
import io
from datetime import date as date_cls
from homeassistant.util import dt as dt_util
import json
import logging
import re
from pathlib import Path
import voluptuous as vol

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import (
    CoreState,
    EVENT_HOMEASSISTANT_STARTED,
    HomeAssistant,
    ServiceCall,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.start import async_at_started

from .const import (
    ATTR_DATE,
    ATTR_DATE_FROM,
    ATTR_DATE_TO,
    ATTR_INDEX,
    ATTR_PRICE_EUR,
    ATTR_QTY_BAGS,
    ATTR_QTY_KG,
    ATTR_TYPES,
    ATTR_UNIT,
    CONF_BAG_PRICE,
    CONF_PRICE_PER_KG,
    CONF_BAG_WEIGHT_KG,
    CONF_CALORIFIC_VALUE,
    CONF_NETTOYAGE_REMINDER_BAGS,
    CONF_NETTOYAGE_REMINDER_DAYS,
    CONF_OBLIGATION_NOTIFY_DAYS,
    CONF_OBLIGATION_NOTIFY_SERVICE,
    CONF_POELES,
    CONF_SEASON_START_MONTH,
    DEFAULT_BAG_PRICE,
    DEFAULT_OBLIGATION_NOTIFY_DAYS,
    OBLIGATION_CHECK_HOUR,
    OBLIGATION_KINDS,
    OBLIGATIONS_DATA_KEY,
    DEFAULT_PRICE_PER_KG,
    DEFAULT_BAG_WEIGHT_KG,
    DEFAULT_CALORIFIC_VALUE,
    DEFAULT_SEASON_START_MONTH,
    DOMAIN,
    ATTR_NOTE,
    ENTRY_TYPE_CONSUMPTION,
    ENTRY_TYPE_ENTRETIEN,
    ENTRY_TYPE_MAINTENANCE,
    ENTRY_TYPE_NETTOYAGE,
    ENTRY_TYPE_PURCHASE,
    ATTR_STOCK_INITIAL_BAGS,
    ATTR_STOCK_INITIAL_KG,
    SERVICE_DELETE_ENTRY,
    SERVICE_DELETE_SEASON,
    SERVICE_EDIT_ENTRY,
    SERVICE_EXPORT_CSV,
    SERVICE_LOG_CONSUMPTION,
    SERVICE_LOG_ENTRETIEN,
    SERVICE_LOG_MAINTENANCE,
    SERVICE_LOG_NETTOYAGE,
    SERVICE_LOG_PURCHASE,
    SERVICE_SET_OBLIGATION,
    SERVICE_SET_STOCK_INITIAL,
    SERVICE_UNDO_LAST_ENTRY,
)
from .rappel_nettoyage import NettoyageReminder
from .journal import PelletJournal, season_for_date
from .obligations import ObligationManager
from .ws_api import async_register_ws_api

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor"]


CARD_URL_PATH = "/suivi_stock_pellet/suivi-stock-pellet-card.js"
_MANIFEST_PATH = Path(__file__).parent / "manifest.json"
CARD_VERSION = json.loads(_MANIFEST_PATH.read_text())["version"]

# Labels used only for the CSV export - the journal itself keeps storing the
# English type keys (consumption/purchase/maintenance/entretien) unchanged.
_EXPORT_TYPE_LABELS = {
    ENTRY_TYPE_PURCHASE: "Achat",
    ENTRY_TYPE_CONSUMPTION: "Consommation",
    ENTRY_TYPE_MAINTENANCE: "Maintenance",
    ENTRY_TYPE_ENTRETIEN: "Entretien",
    ENTRY_TYPE_NETTOYAGE: "Nettoyage",
}

def _valid_season(value: str) -> str:
    """Validate a season key is 'AAAA-AAAA' with two consecutive years.

    A plain regex alone accepted nonsense like
    "2025-2037" or "2026-2026" - anything the season override fields
    (services and the card's "Saison" field) could feed straight into
    storage as a brand new, permanently listed season.
    """
    match = re.match(r"^(\d{4})-(\d{4})$", value or "")
    if not match or int(match.group(2)) != int(match.group(1)) + 1:
        raise vol.Invalid(
            f"'{value}' n'est pas une saison valide (attendu AAAA-AAAA avec "
            "deux années consécutives, ex. 2025-2026)"
        )
    return value

LOG_CONSUMPTION_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_QTY_BAGS): vol.All(vol.Coerce(float), vol.Range(min=0.01)),
        vol.Optional(ATTR_QTY_KG): vol.All(vol.Coerce(float), vol.Range(min=0.01)),
        vol.Optional(ATTR_UNIT, default="bag"): vol.In(["bag", "kg"]),
        vol.Optional(ATTR_DATE): cv.date,
        vol.Optional("season"): _valid_season,
        # Nom du poele si plusieurs sont configures - voir services.yaml et
        # journal.async_add_entry (jamais applique sur un achat). Absent de
        # ce schema jusqu'ici: la carte/services.yaml le documentaient et
        # l'envoyaient deja, mais vol.Schema (extra=PREVENT_EXTRA par
        # defaut) le rejetait ou le laissait silencieusement de cote avant
        # meme d'atteindre _handle_log_consumption - le suivi par poele ne
        # fonctionnait donc jamais via la carte ou les services, seulement
        # en appelant journal.py directement (ce que font les tests).
        vol.Optional("poele"): cv.string,
    }
)

LOG_PURCHASE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_QTY_BAGS): vol.All(vol.Coerce(float), vol.Range(min=0.01)),
        vol.Optional(ATTR_QTY_KG): vol.All(vol.Coerce(float), vol.Range(min=0.01)),
        vol.Optional(ATTR_UNIT, default="bag"): vol.In(["bag", "kg"]),
        vol.Optional(ATTR_PRICE_EUR): vol.All(vol.Coerce(float), vol.Range(min=0)),
        vol.Optional(ATTR_DATE): cv.date,
        vol.Optional("season"): _valid_season,
        # Pas de "poele" ici volontairement : un achat n'est jamais
        # rattache a un poele (le stock reste une quantite unique et
        # partagee) - meme regle que journal.async_add_entry.
    }
)

UNDO_LAST_ENTRY_SCHEMA = vol.Schema(
    {
        # Optional so calling with no data keeps undoing whichever season
        # "today" falls into (unchanged default behaviour) - passing an
        # explicit season lets this correct a historical season's journal
        # instead (e.g. fixing a backfill mistake).
        vol.Optional("season"): _valid_season,
    }
)

EDIT_ENTRY_SCHEMA = vol.Schema(
    {
        vol.Required("season"): _valid_season,
        vol.Required(ATTR_INDEX): vol.Coerce(int),
        vol.Optional(ATTR_QTY_BAGS): vol.All(vol.Coerce(float), vol.Range(min=0.01)),
        vol.Optional(ATTR_QTY_KG): vol.All(vol.Coerce(float), vol.Range(min=0.01)),
        vol.Optional(ATTR_UNIT): vol.In(["bag", "kg"]),
        vol.Optional(ATTR_PRICE_EUR): vol.All(vol.Coerce(float), vol.Range(min=0)),
        vol.Optional(ATTR_DATE): cv.date,
        vol.Optional(ATTR_NOTE): cv.string,
        # Explicit destination season for a deliberate move (e.g. correcting
        # a purchase filed under the wrong season). Never auto-derived from
        # ATTR_DATE - see _handle_edit_entry.
        vol.Optional("new_season"): _valid_season,
        # Nom du poele a assigner, ou chaine vide pour retirer
        # l'assignation existante (voir README: "envoyer une chaîne vide
        # pour retirer l'assignation existante") - _handle_edit_entry
        # traduit cette chaine vide en clear_poele=True pour
        # journal.async_edit_entry, qui distingue les deux cas.
        vol.Optional("poele"): cv.string,
    }
)

DELETE_ENTRY_SCHEMA = vol.Schema(
    {
        vol.Required("season"): _valid_season,
        vol.Required(ATTR_INDEX): vol.Coerce(int),
    }
)

SET_STOCK_INITIAL_SCHEMA = vol.Schema(
    {
        vol.Required("season"): _valid_season,
        vol.Optional(ATTR_STOCK_INITIAL_BAGS): vol.All(
            vol.Coerce(float), vol.Range(min=0)
        ),
        vol.Optional(ATTR_STOCK_INITIAL_KG): vol.All(
            vol.Coerce(float), vol.Range(min=0)
        ),
        vol.Optional(ATTR_UNIT, default="bag"): vol.In(["bag", "kg"]),
    }
)

DELETE_SEASON_SCHEMA = vol.Schema(
    {
        vol.Required("season"): _valid_season,
    }
)

LOG_MAINTENANCE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_PRICE_EUR): vol.All(vol.Coerce(float), vol.Range(min=0)),
        vol.Optional(ATTR_DATE): cv.date,
        vol.Optional("season"): _valid_season,
        vol.Optional(ATTR_NOTE): cv.string,
        vol.Optional("poele"): cv.string,
    }
)

LOG_ENTRETIEN_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_PRICE_EUR): vol.All(vol.Coerce(float), vol.Range(min=0)),
        vol.Optional(ATTR_DATE): cv.date,
        vol.Optional("season"): _valid_season,
        vol.Optional(ATTR_NOTE): cv.string,
        vol.Optional("poele"): cv.string,
    }
)

LOG_NETTOYAGE_SCHEMA = vol.Schema(
    {
        # Pas de price_eur : le nettoyage est un evenement pur (date +
        # note), jamais un cout - contrairement a maintenance/entretien.
        vol.Optional(ATTR_DATE): cv.date,
        vol.Optional("season"): _valid_season,
        vol.Optional(ATTR_NOTE): cv.string,
        vol.Optional("poele"): cv.string,
    }
)

SET_OBLIGATION_SCHEMA = vol.Schema(
    {
        vol.Required("kind"): vol.In(list(OBLIGATION_KINDS)),
        # Soit une date (derniere intervention), soit clear: true pour
        # effacer ; verifie dans le handler.
        vol.Optional(ATTR_DATE): cv.date,
        vol.Optional("clear", default=False): cv.boolean,
        vol.Optional("poele"): cv.string,
        # Informations indicatives : n'entrent dans aucun calcul.
        vol.Optional("company"): vol.Any(None, cv.string),
        vol.Optional("note"): vol.Any(None, cv.string),
        vol.Optional("cost"): vol.Any(None, "", vol.Coerce(float)),
        vol.Optional("cost_included"): cv.boolean,
    }
)

EXPORT_CSV_SCHEMA = vol.Schema(
    {
        vol.Optional("season"): _valid_season,
        vol.Optional(ATTR_DATE_FROM): cv.date,
        vol.Optional(ATTR_DATE_TO): cv.date,
        vol.Optional(ATTR_TYPES): vol.All(
            cv.ensure_list,
            [
                vol.In(
                    [
                        ENTRY_TYPE_PURCHASE,
                        ENTRY_TYPE_CONSUMPTION,
                        ENTRY_TYPE_MAINTENANCE,
                        ENTRY_TYPE_ENTRETIEN,
                        ENTRY_TYPE_NETTOYAGE,
                    ]
                )
            ],
        ),
    }
)

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Suivi Stock Pellet from a config entry."""
    journal = PelletJournal(hass, entry.entry_id)
    await journal.async_load()
    await journal.async_prune_empty_seasons()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = journal

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    obligations = await _async_setup_obligations(hass, entry)
    nettoyage_check = await _async_setup_nettoyage_reminder(hass, entry, journal)

    def _start_month() -> int:
        return entry.options.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)

    def _bag_weight() -> float:
        return entry.options.get(CONF_BAG_WEIGHT_KG, DEFAULT_BAG_WEIGHT_KG)

    def _calorific_value() -> float:
        return entry.options.get(CONF_CALORIFIC_VALUE, DEFAULT_CALORIFIC_VALUE)

    def _notify() -> None:
        async_dispatcher_send(hass, f"suivi_stock_pellet_update_{entry.entry_id}")

    async def _handle_set_obligation(call: ServiceCall) -> None:
        kind = call.data["kind"]
        poele = call.data.get("poele") or ""
        clear = call.data.get("clear", False)
        value = call.data.get(ATTR_DATE)
        if clear == (value is not None):
            raise ServiceValidationError(
                "Indique soit une date, soit clear: true pour l'effacer"
            )
        details = {k: call.data[k] for k in ("company", "note", "cost", "cost_included") if k in call.data}
        if clear and details:
            raise ServiceValidationError(
                "Entreprise, note et coût ne peuvent pas accompagner un effacement"
            )
        try:
            await obligations.async_set_date(
                poele, kind, None if clear else value, details or None
            )
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        _notify()

    async def _handle_log_consumption(call: ServiceCall) -> None:
        unit = call.data.get(ATTR_UNIT, "bag")
        qty = call.data.get(ATTR_QTY_BAGS) if unit == "bag" else call.data.get(ATTR_QTY_KG)
        if qty is None:
            raise ServiceValidationError("Quantité manquante pour l'unité choisie")
        entry_date = call.data.get(ATTR_DATE, dt_util.now().date())
        season = call.data.get("season") or season_for_date(entry_date, _start_month())
        poele = call.data.get("poele") or None
        current = journal.totals(season, as_of_date=entry_date.isoformat(), default_bag_weight_kg=_bag_weight(), season_start_month=_start_month())
        requested_kg = qty if unit == "kg" else qty * _bag_weight()
        if requested_kg > current["stock_kg"] + 1e-9:
            raise ServiceValidationError(
                f"Stock insuffisant pour la saison {season} : "
                f"{current['stock_kg']:.2f} kg disponible(s), {requested_kg:.2f} kg demande(s)"
            )
        # Une consommation antidatee peut etre couverte a sa date mais faire
        # passer le stock sous 0 plus tard (consommations deja saisies apres) :
        # meme garde chronologique que l'edition, la suppression et l'import.
        before_min, after_min = journal.minimum_stock_around_consumption(
            season, entry_date.isoformat(), requested_kg
        )
        if after_min < -1e-9 and after_min < before_min - 1e-9:
            raise ServiceValidationError(
                f"Stock insuffisant pour la saison {season} : cette consommation "
                f"du {entry_date.isoformat()} ferait passer le stock sous 0 a une "
                f"date ulterieure ({-after_min:.2f} sac(s) manquant(s))"
            )
        await journal.async_add_entry(
            season,
            ENTRY_TYPE_CONSUMPTION,
            qty if unit == "bag" else None,
            entry_date.isoformat(),
            bag_weight_kg=_bag_weight(),
            calorific_value=_calorific_value(),
            unit=unit,
            qty_kg=qty if unit == "kg" else None,
            poele=poele,
        )
        _notify()
        await nettoyage_check()

    async def _handle_log_purchase(call: ServiceCall) -> None:
        unit = call.data.get(ATTR_UNIT, "bag")
        qty = call.data.get(ATTR_QTY_BAGS) if unit == "bag" else call.data.get(ATTR_QTY_KG)
        if qty is None:
            raise ServiceValidationError("Quantité manquante pour l'unité choisie")
        price = call.data.get(ATTR_PRICE_EUR)
        if price is None:
            if unit == "bag":
                price = (
                    entry.options.get(CONF_BAG_PRICE, DEFAULT_BAG_PRICE) * qty
                )
            else:
                price = (
                    entry.options.get(CONF_PRICE_PER_KG, DEFAULT_PRICE_PER_KG) * qty
                )
        entry_date = call.data.get(ATTR_DATE, dt_util.now().date())
        season = call.data.get("season") or season_for_date(entry_date, _start_month())
        await journal.async_add_entry(
            season,
            ENTRY_TYPE_PURCHASE,
            qty if unit == "bag" else None,
            entry_date.isoformat(),
            price_eur=price,
            bag_weight_kg=_bag_weight(),
            unit=unit,
            qty_kg=qty if unit == "kg" else None,
        )
        _notify()

    async def _handle_undo_last_entry(call: ServiceCall) -> None:
        season = call.data.get("season") or season_for_date(
            dt_util.now().date(), _start_month()
        )
        removed = await journal.async_undo_last(season)
        if removed is None:
            raise ServiceValidationError(
                f"Aucune saisie a annuler pour la saison {season}"
            )
        _notify()

    async def _handle_edit_entry(call: ServiceCall) -> None:
        season = call.data["season"]
        index = call.data[ATTR_INDEX]
        qty = call.data.get(ATTR_QTY_BAGS)
        qty_kg = call.data.get(ATTR_QTY_KG)
        unit = call.data.get(ATTR_UNIT)
        price = call.data.get(ATTR_PRICE_EUR)
        entry_date = call.data.get(ATTR_DATE)
        new_season = call.data.get("new_season")
        note = call.data.get(ATTR_NOTE)
        # "poele" absent du call.data -> inchange (poele=None, clear_poele=
        # False). Une chaine vide explicite -> retire l'assignation
        # existante (clear_poele=True), voir README. Toute autre valeur ->
        # nouvelle assignation. journal.async_edit_entry distingue ces deux
        # intentions via deux parametres separes (poele / clear_poele),
        # jamais via une simple chaine vide.
        poele_raw = call.data.get("poele")
        poele = poele_raw or None
        clear_poele = poele_raw == ""
        # NOTE: editing an entry never re-derives its season from the
        # (possibly unchanged) date field - a purchase/consumption can be
        # deliberately filed under a season other than the one its date
        # would naturally imply (e.g. buying pellets in summer for the
        # season starting in September, via the "season" override field
        # on log_purchase/log_consumption). Silently recomputing the
        # season here on every edit - even one that only touches price or
        # qty, since the form always resends the existing date - used to
        # snap such entries back to their date-implied season, discarding
        # that deliberate placement. See GitHub issue: edit "moves" an
        # entry to the wrong season.
        try:
            updated = await journal.async_edit_entry(
                season,
                index,
                qty_bags=qty,
                price_eur=price,
                entry_date=entry_date.isoformat() if entry_date else None,
                new_season=new_season,
                unit=unit,
                qty_kg=qty_kg,
                note=note,
                poele=poele,
                clear_poele=clear_poele,
            )
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        if updated is None:
            raise ServiceValidationError(
                f"Entree introuvable (saison {season}, index {index})"
            )
        _notify()

    async def _handle_delete_entry(call: ServiceCall) -> None:
        season = call.data["season"]
        index = call.data[ATTR_INDEX]
        try:
            removed = await journal.async_delete_entry(season, index)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        if removed is None:
            raise ServiceValidationError(
                f"Entree introuvable (saison {season}, index {index})"
            )
        _notify()

    async def _handle_set_stock_initial(call: ServiceCall) -> None:
        season = call.data["season"]
        unit = call.data.get(ATTR_UNIT, "bag")
        if unit == "kg":
            qty = call.data.get(ATTR_STOCK_INITIAL_KG)
            value = qty / _bag_weight() if qty is not None else None
        else:
            value = call.data.get(ATTR_STOCK_INITIAL_BAGS)
        if value is None:
            raise ServiceValidationError("Quantité manquante pour l'unité choisie")
        try:
            await journal.async_set_stock_initial(season, value)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        _notify()

    async def _handle_delete_season(call: ServiceCall) -> None:
        season = call.data["season"]
        removed = await journal.async_delete_season(season)
        if not removed:
            raise ServiceValidationError(f"Saison introuvable : {season}")
        _notify()

    async def _handle_log_maintenance(call: ServiceCall) -> None:
        price = call.data[ATTR_PRICE_EUR]
        note = call.data.get(ATTR_NOTE)
        entry_date = call.data.get(ATTR_DATE, dt_util.now().date())
        season = call.data.get("season") or season_for_date(entry_date, _start_month())
        poele = call.data.get("poele") or None
        await journal.async_add_entry(
            season,
            ENTRY_TYPE_MAINTENANCE,
            None,
            entry_date.isoformat(),
            price_eur=price,
            note=note,
            poele=poele,
        )
        _notify()

    async def _handle_log_entretien(call: ServiceCall) -> None:
        price = call.data[ATTR_PRICE_EUR]
        note = call.data.get(ATTR_NOTE)
        entry_date = call.data.get(ATTR_DATE, dt_util.now().date())
        season = call.data.get("season") or season_for_date(entry_date, _start_month())
        poele = call.data.get("poele") or None
        await journal.async_add_entry(
            season,
            ENTRY_TYPE_ENTRETIEN,
            None,
            entry_date.isoformat(),
            price_eur=price,
            note=note,
            poele=poele,
        )
        _notify()

    async def _handle_log_nettoyage(call: ServiceCall) -> None:
        note = call.data.get(ATTR_NOTE)
        entry_date = call.data.get(ATTR_DATE, dt_util.now().date())
        season = call.data.get("season") or season_for_date(entry_date, _start_month())
        poele = call.data.get("poele") or None
        await journal.async_add_entry(
            season,
            ENTRY_TYPE_NETTOYAGE,
            None,
            entry_date.isoformat(),
            note=note,
            poele=poele,
        )
        _notify()
        await nettoyage_check()

    async def _handle_export_csv(call: ServiceCall) -> dict[str, str | int]:
        """Export the journal to CSV, filtered by season/date range/type.

        Reads only data the journal already stores - no new field is
        introduced. "Note" is therefore populated for maintenance/entretien/
        nettoyage rows (the only types that have ever carried a note) and
        left empty for achat/consommation rows, by design. Nettoyage rows
        never carry a price_eur, so their "Prix total"/"Prix par sac"
        columns are always empty, same as a row with no price recorded.
        "Poele" is likewise only ever populated for consommation/
        maintenance/entretien rows that were actually tagged with one
        (never achat/nettoyage, same restriction as async_add_entry) -
        previously this column did not exist at all, so re-importing an
        exported journal silently lost the poele association even though
        the journal itself still had it; the CSV importer's "Poele"
        column (csv_import.py) reads this same header back. Kept as the
        LAST column (after Note), matching the documented contract in
        README.md's "Suivi de plusieurs poêles" section ("L'export CSV
        ajoute une colonne Poêle en dernière position") - the README had
        described this column before the export code actually wrote it.
        """
        season_filter = call.data.get("season")
        date_from = call.data.get(ATTR_DATE_FROM)
        date_to = call.data.get(ATTR_DATE_TO)
        types_filter = set(call.data.get(ATTR_TYPES) or [])

        seasons = [season_filter] if season_filter else journal.seasons()

        rows: list[tuple[str, str, str, float | None, float | None, float | None, str, str, str]] = []
        for season in seasons:
            for item in journal.entries(season):
                entry_date = date_cls.fromisoformat(item["date"])
                if date_from is not None and entry_date < date_from:
                    continue
                if date_to is not None and entry_date > date_to:
                    continue
                if types_filter and item["type"] not in types_filter:
                    continue
                # La quantite est exportee dans l'unite saisie, precisee par la
                # colonne "Unite" relue par l'import CSV.
                unit = item.get("unit", "bag")
                qty = item.get("qty_kg") if unit == "kg" else item.get("qty_bags")
                unit_label = "" if qty is None else ("kg" if unit == "kg" else "sac")
                price = item.get("price_eur")
                price_per_bag = None
                if (
                    item["type"] == ENTRY_TYPE_PURCHASE
                    and item.get("unit", "bag") == "bag"
                    and qty
                    and price is not None
                ):
                    price_per_bag = round(price / qty, 2)
                rows.append(
                    (
                        season,
                        item["date"],
                        _EXPORT_TYPE_LABELS.get(item["type"], item["type"]),
                        qty,
                        price_per_bag,
                        price,
                        item.get("note") or "",
                        item.get("poele") or "",
                        unit_label,
                    )
                )

        rows.sort(key=lambda r: (r[0], r[1]))

        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";")
        writer.writerow(
            ["Saison", "Date", "Type", "Quantite", "Prix par sac", "Prix total", "Note", "Poele", "Unite"]
        )
        for season, entry_date, label, qty, price_per_bag, price, note, poele, unit_label in rows:
            writer.writerow(
                [
                    season,
                    entry_date,
                    label,
                    "" if qty is None else qty,
                    "" if price_per_bag is None else price_per_bag,
                    "" if price is None else price,
                    note,
                    poele,
                    unit_label,
                ]
            )

        return {"csv": buffer.getvalue(), "row_count": len(rows)}

    hass.services.async_register(
        DOMAIN,
        SERVICE_LOG_CONSUMPTION,
        _handle_log_consumption,
        schema=LOG_CONSUMPTION_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_LOG_PURCHASE, _handle_log_purchase, schema=LOG_PURCHASE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_UNDO_LAST_ENTRY,
        _handle_undo_last_entry,
        schema=UNDO_LAST_ENTRY_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_EDIT_ENTRY,
        _handle_edit_entry,
        schema=EDIT_ENTRY_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_DELETE_ENTRY,
        _handle_delete_entry,
        schema=DELETE_ENTRY_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_STOCK_INITIAL,
        _handle_set_stock_initial,
        schema=SET_STOCK_INITIAL_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_DELETE_SEASON,
        _handle_delete_season,
        schema=DELETE_SEASON_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_LOG_MAINTENANCE,
        _handle_log_maintenance,
        schema=LOG_MAINTENANCE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_LOG_ENTRETIEN,
        _handle_log_entretien,
        schema=LOG_ENTRETIEN_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_LOG_NETTOYAGE,
        _handle_log_nettoyage,
        schema=LOG_NETTOYAGE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_EXPORT_CSV,
        _handle_export_csv,
        schema=EXPORT_CSV_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_OBLIGATION,
        _handle_set_obligation,
        schema=SET_OBLIGATION_SCHEMA,
    )

    async_register_ws_api(hass)

    async def _setup_frontend(_event=None) -> None:
        await _async_register_card(hass)

    if hass.state == CoreState.running:
        await _setup_frontend()
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _setup_frontend)

    def _remove_services() -> None:
        for service in (
            SERVICE_LOG_CONSUMPTION,
            SERVICE_LOG_PURCHASE,
            SERVICE_UNDO_LAST_ENTRY,
            SERVICE_EDIT_ENTRY,
            SERVICE_DELETE_ENTRY,
            SERVICE_SET_STOCK_INITIAL,
            SERVICE_DELETE_SEASON,
            SERVICE_LOG_MAINTENANCE,
            SERVICE_LOG_ENTRETIEN,
            SERVICE_LOG_NETTOYAGE,
            SERVICE_EXPORT_CSV,
            SERVICE_SET_OBLIGATION,
        ):
            if hass.services.has_service(DOMAIN, service):
                hass.services.async_remove(DOMAIN, service)

    entry.async_on_unload(_remove_services)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True

async def _async_register_card(hass: HomeAssistant) -> None:
    """Serve the Lovelace card from this integration and auto-register it.

    This avoids asking the user to manually add a Lovelace resource: the
    card is served locally by Home Assistant and injected on every
    dashboard load, the same way built-in frontend assets are.
    """
    flag = f"{DOMAIN}_card_registered"
    if not hass.data.get(flag):
        hass.data[flag] = True
        card_path = Path(__file__).parent / "www" / "suivi-stock-pellet-card.js"
        # cache_headers=True: the URL already carries a cache-buster
        # (?v={CARD_VERSION}), so a version bump changes the URL and is
        # never served stale. Letting the browser cache the file makes
        # subsequent page loads near-instant, shrinking the window in
        # which the custom element registration can lose the race
        # against Lovelace's view construction (see
        # _async_sync_lovelace_resource docstring below).
        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARD_URL_PATH, str(card_path), cache_headers=True)]
        )

    await _async_sync_lovelace_resource(hass)

async def _async_sync_lovelace_resource(hass: HomeAssistant, _now=None) -> None:
    """Register the card as a real Lovelace resource (the normal way).

    This is deliberately the ONLY loading path used when it succeeds.
    Every other well-behaved custom card (installed via HACS) is loaded
    exactly this way: as a plain Lovelace resource that the frontend's
    dashboard bootstrap explicitly awaits before constructing any view.
    That await is what protects those cards from ever showing "Custom
    element doesn't exist".

    add_extra_js_url() instead injects a raw <script type="module"> tag
    into index.html, which is NOT part of that awaited resource list -
    the dashboard can start building cards before it resolves. Calling
    both for the same URL (as earlier versions of this integration did)
    let the browser register the module via this unawaited path,
    silently opting this card out of the same protection every other
    custom card gets - hence the seemingly random "Custom element
    doesn't exist" errors some users saw, even though the file itself
    loaded fine (no 404, no console error). add_extra_js_url is now
    used ONLY as a fallback below, when the proper resource can't be
    registered at all (YAML-mode dashboards).

    If Lovelace itself isn't ready yet (hass.data["lovelace"] not
    populated - a startup race), this retries every 5 seconds
    indefinitely, since Lovelace always eventually loads. YAML-mode
    dashboards (no `resources.async_create_item`) are a permanent
    state, not a race, so that case falls back to add_extra_js_url
    once instead of retrying forever.
    """
    lovelace_data = hass.data.get("lovelace")
    resources = getattr(lovelace_data, "resources", None)
    if resources is None:
        _LOGGER.debug("Lovelace not ready yet, retrying resource sync in 5s")
        async_call_later(hass, 5, _async_sync_lovelace_resource)
        return

    if not hasattr(resources, "async_create_item"):
        _LOGGER.warning(
            "Lovelace resources are in YAML mode; the card cannot be "
            "auto-registered as a proper resource. Falling back to "
            "add_extra_js_url (works, but loses the load-order "
            "protection other custom cards get - consider adding the "
            "resource by hand in your YAML dashboard config instead)."
        )
        add_extra_js_url(hass, f"{CARD_URL_PATH}?v={CARD_VERSION}")
        return

    target_url = f"{CARD_URL_PATH}?v={CARD_VERSION}"
    try:
        if not getattr(resources, "loaded", False):
            await resources.async_load()

        existing = next(
            (
                item
                for item in resources.async_items()
                if str(item.get("url", "")).split("?", 1)[0] == CARD_URL_PATH
            ),
            None,
        )
        if existing is None:
            await resources.async_create_item(
                {"res_type": "module", "url": target_url}
            )
        elif existing.get("url") != target_url:
            await resources.async_update_item(existing["id"], {"url": target_url})
    except Exception:  # noqa: BLE001
        _LOGGER.warning(
            "Could not auto-register the Lovelace resource for the card; "
            "falling back to add_extra_js_url (works, but loses the "
            "load-order protection other custom cards get).",
            exc_info=True,
        )
        add_extra_js_url(hass, f"{CARD_URL_PATH}?v={CARD_VERSION}")

async def _async_setup_obligations(
    hass: HomeAssistant, entry: ConfigEntry
) -> ObligationManager:
    """Load the annual-obligation dates and schedule their notifications.

    Le controle tourne chaque jour a OBLIGATION_CHECK_HOUR et une fois au
    demarrage de Home Assistant (rattrapage si il etait eteint a l'heure
    prevue). Chaque echeance n'est notifiee qu'une fois : le marqueur est
    conserve dans le stockage, donc il survit aux redemarrages.
    """
    manager = ObligationManager(hass, entry.entry_id)
    await manager.async_load()
    await manager.async_sync_poeles(entry.options.get(CONF_POELES, []) or [])
    hass.data.setdefault(OBLIGATIONS_DATA_KEY, {})[entry.entry_id] = manager

    async def _check(_now=None) -> None:
        try:
            await manager.async_check_notifications(
                dt_util.now().date(),
                entry.options.get(
                    CONF_OBLIGATION_NOTIFY_DAYS, DEFAULT_OBLIGATION_NOTIFY_DAYS
                ),
                entry.options.get(CONF_OBLIGATION_NOTIFY_SERVICE) or None,
                entry.options.get(CONF_POELES, []) or [],
            )
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Controle des obligations annuelles en echec")

    entry.async_on_unload(
        async_track_time_change(
            hass, _check, hour=OBLIGATION_CHECK_HOUR, minute=0, second=0
        )
    )
    entry.async_on_unload(async_at_started(hass, _check))
    return manager


async def _async_setup_nettoyage_reminder(
    hass: HomeAssistant, entry: ConfigEntry, journal: PelletJournal
):
    """Rappel de nettoyage courant (optionnel) : renvoie la fonction de controle.

    Desactive par defaut : sans seuil regle, le controle ne fait rien. Il
    tourne chaque jour a OBLIGATION_CHECK_HOUR, au demarrage de Home
    Assistant, et apres chaque consommation ou nettoyage saisi. Chaque cycle
    de nettoyage n'est notifie qu'une fois (marqueur conserve au stockage).
    """
    reminder = NettoyageReminder(hass, entry.entry_id)
    await reminder.async_load()

    async def _check(_now=None) -> None:
        try:
            await reminder.async_check(
                journal,
                entry.options.get(CONF_POELES, []) or [],
                dt_util.now().date(),
                entry.options.get(CONF_NETTOYAGE_REMINDER_BAGS, 0),
                entry.options.get(CONF_NETTOYAGE_REMINDER_DAYS, 0),
                entry.options.get(CONF_OBLIGATION_NOTIFY_SERVICE) or None,
                entry.options.get(CONF_BAG_WEIGHT_KG, DEFAULT_BAG_WEIGHT_KG),
            )
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Controle du rappel de nettoyage en echec")

    entry.async_on_unload(
        async_track_time_change(
            hass, _check, hour=OBLIGATION_CHECK_HOUR, minute=0, second=0
        )
    )
    entry.async_on_unload(async_at_started(hass, _check))
    return _check


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the config entry when its options are changed."""
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        hass.data.get(OBLIGATIONS_DATA_KEY, {}).pop(entry.entry_id, None)
    return unload_ok
