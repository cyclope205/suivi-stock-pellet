"""WebSocket API exposing the pellet journal to the Lovelace card.

These are read-only queries (journal contents, per-season summaries,
season-over-season comparison) - no require_admin gate, unlike the
write-side services (edit_entry, delete_entry, set_stock_initial),
so a non-admin household member can still see the card's history,
charts and comparison, matching what a Lovelace dashboard viewer
normally expects to be able to see.
"""
from __future__ import annotations

from datetime import date as date_cls, timedelta
from homeassistant.util import dt as dt_util

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import (
    CONF_BAG_WEIGHT_KG, CONF_CALORIFIC_VALUE, CONF_NETTOYAGE_REMINDER_BAGS,
    CONF_NETTOYAGE_REMINDER_DAYS, CONF_POELES, CONF_SEASON_START_MONTH,
    DEFAULT_BAG_WEIGHT_KG, DEFAULT_CALORIFIC_VALUE, DEFAULT_SEASON_START_MONTH, DOMAIN,
    OBLIGATIONS_DATA_KEY,
)
from .csv_import import CsvImportError, parse_csv_history
from .journal import previous_season_key, season_for_date, season_start_date
from .rappel_nettoyage import statuses as nettoyage_statuses


@websocket_api.websocket_command(
    {
        vol.Required("type"): "suivi_stock_pellet/journal",
        vol.Optional("season"): str,
        vol.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def _ws_get_journal(hass: HomeAssistant, connection, msg) -> None:
    stored = list(hass.data.get(DOMAIN, {}).items())
    if not stored:
        connection.send_error(msg["id"], "not_found", "Integration not set up")
        return

    requested_entry_id = msg.get("entry_id")
    if requested_entry_id:
        match = [(eid, j) for eid, j in stored if eid == requested_entry_id]
        if not match:
            connection.send_error(msg["id"], "not_found", "Integration entry not found")
            return
        entry_id, journal = match[0]
    else:
        entry_id, journal = stored[0]
    config_entry = hass.config_entries.async_get_entry(entry_id)
    start_month = (
        config_entry.options.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)
        if config_entry
        else DEFAULT_SEASON_START_MONTH
    )
    season = msg.get("season") or season_for_date(dt_util.now().date(), start_month)
    calorific_value = config_entry.options.get(CONF_CALORIFIC_VALUE, DEFAULT_CALORIFIC_VALUE) if config_entry else DEFAULT_CALORIFIC_VALUE

    # Bound the "Jours de suivi" count (real_days_logged) to this season's
    # own end when it is a CLOSED season being browsed via the card's season
    # selector - otherwise journal.totals() has no as_of_date to work with
    # and _real_days() used to always extend all the way to the real
    # calendar today(), making a long-finished season's day count keep
    # climbing forever instead of staying frozen at its real length. The
    # live current season keeps using today, unchanged.
    real_current_season = season_for_date(dt_util.now().date(), start_month)
    if season == real_current_season:
        as_of_date = dt_util.now().date().isoformat()
    else:
        entry_dates = [e["date"] for e in journal.entries(season)]
        as_of_date = max(entry_dates) if entry_dates else None

    connection.send_result(
        msg["id"],
        {
            "season": season,
            "seasons": journal.seasons(),
            "entries": journal.entries(season),
            "totals": journal.totals(season, as_of_date=as_of_date, season_start_month=start_month, default_calorific_value=calorific_value),
            "start_month": start_month,
        },
    )


@websocket_api.websocket_command({vol.Required("type"): "suivi_stock_pellet/seasons_summary",
        vol.Optional("entry_id"): str,
    })
@websocket_api.async_response
async def _ws_get_seasons_summary(hass: HomeAssistant, connection, msg) -> None:
    stored = list(hass.data.get(DOMAIN, {}).items())
    if not stored:
        connection.send_error(msg["id"], "not_found", "Integration not set up")
        return

    requested_entry_id = msg.get("entry_id")
    if requested_entry_id:
        match = [(eid, j) for eid, j in stored if eid == requested_entry_id]
        if not match:
            connection.send_error(msg["id"], "not_found", "Integration entry not found")
            return
        entry_id, journal = match[0]
    else:
        entry_id, journal = stored[0]

    config_entry = hass.config_entries.async_get_entry(entry_id)
    start_month = (
        config_entry.options.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)
        if config_entry
        else DEFAULT_SEASON_START_MONTH
    )
    current_season = season_for_date(dt_util.now().date(), start_month)
    calorific_value = config_entry.options.get(CONF_CALORIFIC_VALUE, DEFAULT_CALORIFIC_VALUE) if config_entry else DEFAULT_CALORIFIC_VALUE

    summary = []
    display_unit = (
        config_entry.options.get("display_unit", "bag")
        if config_entry
        else "bag"
    )
    for season in journal.seasons():
        totals = journal.totals(season, season_start_month=start_month, default_calorific_value=calorific_value)
        # Use the weighted-average price (blends carried-over stock
        # value with this seasons own purchases) instead of a plain
        # spent/purchased ratio, so this chart matches the rest of the
        # card and journal.totals().
        summary.append(
            {
                "season": season,
                "avg_price_eur": (
                    totals["avg_price_per_kg"]
                    if display_unit == "kg"
                    else totals["avg_price_per_bag"]
                ) or None,
                "avg_price_per_kg": totals["avg_price_per_kg"],
                "avg_price_per_bag": totals["avg_price_per_bag"],
                "avg_price_display": (
                    totals["avg_price_per_kg"] if display_unit == "kg"
                    else totals["avg_price_per_bag"]
                ) or None,
                "current": season == current_season,
                **totals,
            }
        )

    connection.send_result(msg["id"], {"display_unit": display_unit, "seasons": summary})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "suivi_stock_pellet/season_comparison",
        vol.Optional("season"): str,
    }
)
@websocket_api.async_response
async def _ws_get_season_comparison(hass: HomeAssistant, connection, msg) -> None:
    stored = list(hass.data.get(DOMAIN, {}).items())
    if not stored:
        connection.send_error(msg["id"], "not_found", "Integration not set up")
        return

    entry_id, journal = stored[0]
    config_entry = hass.config_entries.async_get_entry(entry_id)
    start_month = (
        config_entry.options.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)
        if config_entry
        else DEFAULT_SEASON_START_MONTH
    )
    calorific_value = config_entry.options.get(CONF_CALORIFIC_VALUE, DEFAULT_CALORIFIC_VALUE) if config_entry else DEFAULT_CALORIFIC_VALUE
    today = dt_util.now().date()
    real_current_season = season_for_date(today, start_month)
    season = msg.get("season") or real_current_season
    previous_season = previous_season_key(season)

    if season == real_current_season:
        as_of_current = today
    else:
        entry_dates = [e["date"] for e in journal.entries(season)]
        as_of_current = (
            date_cls.fromisoformat(max(entry_dates))
            if entry_dates
            else season_start_date(season, start_month)
        )

    current_totals = journal.totals(season, as_of_date=as_of_current.isoformat(), season_start_month=start_month, default_calorific_value=calorific_value)
    result = {
        "current_season": season,
        "current_consumed_bags": current_totals["consumed_bags"],
        "current_consumed_kg": current_totals["consumed_kg"],
        "current_spent_eur": current_totals["spent_eur"],
        "previous_season": previous_season,
        "previous_consumed_bags": None,
        "previous_consumed_kg": None,
        "previous_spent_eur": None,
        "as_of_current": as_of_current.isoformat(),
        "as_of_previous": None,
        "pct_diff": None,
        "eur_diff": None,
    }

    if previous_season in journal.seasons():
        days_elapsed = (as_of_current - season_start_date(season, start_month)).days
        as_of_previous = season_start_date(previous_season, start_month) + timedelta(
            days=days_elapsed
        )
        previous_totals = journal.totals(
            previous_season, as_of_date=as_of_previous.isoformat(), season_start_month=start_month, default_calorific_value=calorific_value
        )
        previous_consumed = previous_totals["consumed_bags"]
        previous_consumed_kg = previous_totals["consumed_kg"]
        previous_spent = previous_totals["spent_eur"]
        result["previous_consumed_bags"] = previous_consumed
        result["previous_consumed_kg"] = previous_consumed_kg
        result["previous_spent_eur"] = previous_spent
        result["as_of_previous"] = as_of_previous.isoformat()
        result["eur_diff"] = round(current_totals["spent_eur"] - previous_spent, 2)
        if previous_consumed_kg:
            result["pct_diff"] = round(
                (current_totals["consumed_kg"] - previous_consumed_kg)
                / previous_consumed_kg
                * 100,
                1,
            )

    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {vol.Required("type"): "suivi_stock_pellet/csv_import_preview",
     vol.Required("content"): vol.All(str, vol.Length(min=1, max=2_000_000)),
     vol.Optional("default_season"): str}
)
@websocket_api.async_response
async def _ws_csv_import_preview(hass: HomeAssistant, connection, msg) -> None:
    stored = list(hass.data.get(DOMAIN, {}).items())
    if not stored:
        connection.send_error(msg["id"], "not_found", "Integration not set up")
        return
    entry_id, _journal = stored[0]
    config_entry = hass.config_entries.async_get_entry(entry_id)
    try:
        start_month = (
            config_entry.options.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)
            if config_entry
            else DEFAULT_SEASON_START_MONTH
        )
        parsed = parse_csv_history(
            msg["content"],
            default_season=msg.get("default_season"),
            season_start_month=start_month,
        )
    except (CsvImportError, ValueError) as err:
        connection.send_error(msg["id"], "invalid_csv", str(err))
        return
    connection.send_result(msg["id"], {
        "season": parsed["season"],
        "consumption_count": parsed["consumption_count"],
        "purchase_count": parsed["purchase_count"],
        "maintenance_count": parsed.get("maintenance_count", 0),
        "entretien_count": parsed.get("entretien_count", 0),
        "nettoyage_count": parsed.get("nettoyage_count", 0),
        "consumption_bags": parsed["consumption_bags"],
        "purchase_bags": parsed["purchase_bags"],
        "consumption_kg": parsed.get("consumption_kg", 0),
        "purchase_kg": parsed.get("purchase_kg", 0),
        "maintenance_eur": parsed.get("maintenance_eur", 0),
        "entretien_eur": parsed.get("entretien_eur", 0),
        "entries_preview": parsed["entries"][:20],
    })

@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "suivi_stock_pellet/csv_import_commit",
     vol.Required("content"): vol.All(str, vol.Length(min=1, max=2_000_000)),
     vol.Optional("default_season"): str,
     vol.Optional("skip_duplicates", default=False): bool}
)
@websocket_api.async_response
async def _ws_csv_import_commit(hass: HomeAssistant, connection, msg) -> None:
    stored = list(hass.data.get(DOMAIN, {}).items())
    if not stored:
        connection.send_error(msg["id"], "not_found", "Integration not set up")
        return
    entry_id, journal = stored[0]
    config_entry = hass.config_entries.async_get_entry(entry_id)
    bag_weight = DEFAULT_BAG_WEIGHT_KG
    calorific = config_entry.options.get(CONF_CALORIFIC_VALUE, DEFAULT_CALORIFIC_VALUE) if config_entry else DEFAULT_CALORIFIC_VALUE
    try:
        start_month = (
            config_entry.options.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)
            if config_entry
            else DEFAULT_SEASON_START_MONTH
        )
        parsed = parse_csv_history(
            msg["content"],
            default_season=msg.get("default_season"),
            season_start_month=start_month,
        )
        poeles = config_entry.options.get(CONF_POELES, []) if config_entry else []
        duplicates = []
        for item in parsed["entries"]:
            if any(
                current.get("type") == item["type"]
                and current.get("date") == item["date"]
                and float(current.get("qty_bags", 0) or 0) == float(item.get("qty_bags", 0) or 0)
                and float(current.get("qty_kg", 0) or 0) == float(item.get("qty_kg", 0) or 0)
                and current.get("price_eur") == item.get("price_eur")
                # Comparer aussi le poele : sans ca, deux consommations
                # identiques en date/quantite/prix mais affectees a deux
                # poeles differents etaient vues comme des doublons, et
                # skip_duplicates pouvait en ecarter une a tort. Les
                # entrees sans poele (l'immense majorite, pour quiconque
                # n'utilise pas cette fonctionnalite) continuent de se
                # comparer normalement : current.get("poele") et
                # item.get("poele") valent alors tous les deux None.
                and current.get("poele") == item.get("poele")
                for current in journal.entries(item["season"])
            ):
                duplicates.append(item)
        if duplicates and not msg.get("skip_duplicates", False):
            # Message informatif detaille, groupe par type avec les dates
            # concernees, plutot qu'un simple compteur generique. Les
            # achats sont systematiquement signales a part avec une
            # explication : un achat n'est jamais rattache a un poele
            # (stock partage), donc il apparait forcement a l'identique
            # dans chaque export par poele issu du meme historique - c'est
            # le cas de loin le plus frequent. Les autres types (lies a un
            # poele) ne peuvent en pratique se dupliquer qu'en reimportant
            # deux fois le meme fichier ; pas besoin d'explication
            # particuliere pour ce cas rare, juste le type et les dates.
            type_labels = {
                "purchase": "achat",
                "consumption": "consommation",
                "maintenance": "maintenance",
                "entretien": "entretien",
                "nettoyage": "nettoyage",
            }
            by_type: dict[str, list[str]] = {}
            for dup in duplicates:
                by_type.setdefault(dup["type"], []).append(dup["date"])
            parts_msg = []
            has_purchase = False
            for entry_type, dup_dates in by_type.items():
                label = type_labels.get(entry_type, entry_type)
                dates_str = ", ".join(
                    date_cls.fromisoformat(d).strftime("%d/%m/%Y") for d in sorted(dup_dates)
                )
                if entry_type == "purchase":
                    has_purchase = True
                    parts_msg.append(f"{len(dup_dates)} achat(s) (stock global pellet) : {dates_str}")
                else:
                    parts_msg.append(f"{len(dup_dates)} {label}(s) : {dates_str}")
            joined = (
                parts_msg[0] if len(parts_msg) == 1
                else ", ".join(parts_msg[:-1]) + " et " + parts_msg[-1]
            )
            message = joined + " identique(s) déjà présent(s)."
            if has_purchase:
                message += (
                    " (un achat n'est jamais rattaché à un poêle : il apparaît donc "
                    "dans chaque export par poêle issu du même historique.)"
                )
            if len(poeles) >= 2:
                connection.send_error(msg["id"], "duplicates", message)
            else:
                message += (
                    " Import refusé (un seul poêle ou aucun n'est configuré : ces "
                    "saisies ne peuvent pas être des doublons légitimes d'un export "
                    "par poêle)."
                )
                connection.send_error(msg["id"], "duplicates_blocked", message)
            return
        entries = [item for item in parsed["entries"] if item not in duplicates]
        for item in entries:
            if item["type"] in ("purchase", "consumption"):
                item["bag_weight_kg"] = bag_weight
                if item["type"] == "consumption":
                    item["calorific_value"] = calorific
        await journal.async_import_entries(entries)
        async_dispatcher_send(hass, f"suivi_stock_pellet_update_{entry_id}")
    except (CsvImportError, ValueError) as err:
        connection.send_error(msg["id"], "import_failed", str(err))
        return
    connection.send_result(msg["id"], {
        "season": parsed["season"],
        "imported": len(entries),
        "skipped_duplicates": len(duplicates),
        "consumption_bags": sum(e.get("qty_bags", 0) for e in entries if e["type"] == "consumption"),
        "consumption_kg": sum(e.get("qty_kg", 0) for e in entries if e["type"] == "consumption"),
        "purchase_bags": sum(e.get("qty_bags", 0) for e in entries if e["type"] == "purchase"),
        "purchase_kg": sum(e.get("qty_kg", 0) for e in entries if e["type"] == "purchase"),
        "maintenance_count": sum(1 for e in entries if e["type"] == "maintenance"),
        "entretien_count": sum(1 for e in entries if e["type"] == "entretien"),
        "nettoyage_count": sum(1 for e in entries if e["type"] == "nettoyage"),
    })

@websocket_api.websocket_command(
    {
        vol.Required("type"): "suivi_stock_pellet/poele_totals",
        vol.Optional("season"): str,
        vol.Optional("poele"): str,
        vol.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def _ws_get_poele_totals(hass: HomeAssistant, connection, msg) -> None:
    """Return the configured poele list and, if one is requested, its
    filtered consumption/maintenance totals for the given season.

    Kept as a separate command from suivi_stock_pellet/journal so that
    command's existing response shape never changes for back-compat -
    this is purely additive, only used by card instances that opt into
    the multi-poele feature (>=2 poeles configured). Purchases/stock are
    never filtered by poele (see journal.totals_by_device): they stay a
    single shared figure across every poele.
    """
    stored = list(hass.data.get(DOMAIN, {}).items())
    if not stored:
        connection.send_error(msg["id"], "not_found", "Integration not set up")
        return

    requested_entry_id = msg.get("entry_id")
    if requested_entry_id:
        match = [(eid, j) for eid, j in stored if eid == requested_entry_id]
        if not match:
            connection.send_error(msg["id"], "not_found", "Integration entry not found")
            return
        entry_id, journal = match[0]
    else:
        entry_id, journal = stored[0]
    config_entry = hass.config_entries.async_get_entry(entry_id)
    poeles = config_entry.options.get(CONF_POELES, []) if config_entry else []
    start_month = (
        config_entry.options.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)
        if config_entry
        else DEFAULT_SEASON_START_MONTH
    )
    season = msg.get("season") or season_for_date(dt_util.now().date(), start_month)
    poele = msg.get("poele")

    result = {"season": season, "poeles": poeles}
    if poele:
        default_bag_weight_kg = (
            config_entry.options.get(CONF_BAG_WEIGHT_KG, DEFAULT_BAG_WEIGHT_KG)
            if config_entry else DEFAULT_BAG_WEIGHT_KG
        )
        calorific_value = (
            config_entry.options.get(CONF_CALORIFIC_VALUE, DEFAULT_CALORIFIC_VALUE)
            if config_entry else DEFAULT_CALORIFIC_VALUE
        )
        real_current_season = season_for_date(dt_util.now().date(), start_month)
        if season == real_current_season:
            as_of_date = dt_util.now().date().isoformat()
        else:
            entry_dates = [e["date"] for e in journal.entries(season)]
            as_of_date = max(entry_dates) if entry_dates else None
        result["totals"] = journal.totals_by_device(
            season,
            poele,
            as_of_date=as_of_date,
            default_bag_weight_kg=default_bag_weight_kg,
            default_calorific_value=calorific_value,
        )
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "suivi_stock_pellet/obligations",
        vol.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def _ws_get_obligations(hass: HomeAssistant, connection, msg) -> None:
    """Return the annual-obligation rows (one pair per poele) for the card.

    Lecture seule, commande separee : la reponse des commandes existantes
    ne change pas. Les dates viennent du stockage des obligations, jamais
    du journal.
    """
    stored = list(hass.data.get(OBLIGATIONS_DATA_KEY, {}).items())
    if not stored:
        connection.send_error(msg["id"], "not_found", "Integration not set up")
        return
    requested_entry_id = msg.get("entry_id")
    if requested_entry_id:
        match = [(eid, m) for eid, m in stored if eid == requested_entry_id]
        if not match:
            connection.send_error(msg["id"], "not_found", "Integration entry not found")
            return
        entry_id, manager = match[0]
    else:
        entry_id, manager = stored[0]
    config_entry = hass.config_entries.async_get_entry(entry_id)
    poeles = config_entry.options.get(CONF_POELES, []) if config_entry else []
    connection.send_result(
        msg["id"],
        {
            "poeles": poeles,
            "rows": manager.rows(dt_util.now().date(), poeles),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "suivi_stock_pellet/nettoyage_reminder",
        vol.Optional("entry_id"): str,
    }
)
@websocket_api.async_response
async def _ws_get_nettoyage_reminder(hass: HomeAssistant, connection, msg) -> None:
    """Return the cleaning-reminder status (one per poele) for the card.

    Lecture seule, commande separee. Liste vide tant que le rappel est
    desactive (seuils a 0, valeur par defaut) : la carte n'affiche alors rien.
    """
    stored = list(hass.data.get(DOMAIN, {}).items())
    if not stored:
        connection.send_error(msg["id"], "not_found", "Integration not set up")
        return
    requested_entry_id = msg.get("entry_id")
    if requested_entry_id:
        match = [(eid, j) for eid, j in stored if eid == requested_entry_id]
        if not match:
            connection.send_error(msg["id"], "not_found", "Integration entry not found")
            return
        entry_id, journal = match[0]
    else:
        entry_id, journal = stored[0]
    config_entry = hass.config_entries.async_get_entry(entry_id)
    options = config_entry.options if config_entry else {}
    connection.send_result(
        msg["id"],
        {
            "statuses": nettoyage_statuses(
                journal,
                options.get(CONF_POELES, []) or [],
                dt_util.now().date(),
                options.get(CONF_NETTOYAGE_REMINDER_BAGS, 0),
                options.get(CONF_NETTOYAGE_REMINDER_DAYS, 0),
                options.get(CONF_BAG_WEIGHT_KG, DEFAULT_BAG_WEIGHT_KG),
            )
        },
    )


def async_register_ws_api(hass: HomeAssistant) -> None:
    """Register the websocket commands, once per HA run."""
    flag = f"{DOMAIN}_ws_registered"
    if hass.data.get(flag):
        return
    hass.data[flag] = True
    websocket_api.async_register_command(hass, _ws_get_journal)
    websocket_api.async_register_command(hass, _ws_get_seasons_summary)
    websocket_api.async_register_command(hass, _ws_get_season_comparison)
    websocket_api.async_register_command(hass, _ws_csv_import_preview)
    websocket_api.async_register_command(hass, _ws_csv_import_commit)
    websocket_api.async_register_command(hass, _ws_get_poele_totals)
    websocket_api.async_register_command(hass, _ws_get_obligations)
    websocket_api.async_register_command(hass, _ws_get_nettoyage_reminder)
