"""Journal storage and computed totals for Suivi Stock Pellet.

Only raw journal entries (one per logged consumption or purchase) are
persisted. Stock, spend, and day counts are always recomputed from the
journal on read, so there is nothing that can drift out of sync.
"""
from __future__ import annotations

import math
from datetime import date
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    DEFAULT_BAG_WEIGHT_KG,
    DEFAULT_CALORIFIC_VALUE,
    DEFAULT_SEASON_START_MONTH,
    ENTRY_TYPE_CONSUMPTION,
    ENTRY_TYPE_ENTRETIEN,
    ENTRY_TYPE_MAINTENANCE,
    ENTRY_TYPE_NETTOYAGE,
    ENTRY_TYPE_PURCHASE,
    STORAGE_VERSION,
)

# Types dont la saisie ne porte qu'une date (+ note facultative) : jamais de
# quantite de granules, jamais de cout, jamais pris en compte dans le calcul
# du stock. Entretien/maintenance ont un cout obligatoire ; nettoyage n'en a
# aucun (evenement pur, voir ENTRY_TYPE_NETTOYAGE).
COST_ENTRY_TYPES = (ENTRY_TYPE_MAINTENANCE, ENTRY_TYPE_ENTRETIEN)
DATE_ONLY_ENTRY_TYPES = (ENTRY_TYPE_NETTOYAGE,)
NON_STOCK_ENTRY_TYPES = COST_ENTRY_TYPES + DATE_ONLY_ENTRY_TYPES

_LOGGER = logging.getLogger(__name__)


def _heating_days(
    entries: list[dict[str, Any]],
    season: str,
    season_start_month: int,
    today: date | None = None,
) -> int:
    """Calendar days elapsed from the season's start date to the last
    relevant date.

    Matches the reference spreadsheet, which counts every tracked day of
    the season - including days explicitly logged with zero consumption -
    from the 1st of the season's start month onward, not just days with a
    strictly positive entry. Mirrors _real_days' freezing behaviour: for a
    CLOSED season `today` is the caller-supplied reference date, so a
    finished season doesn't keep growing after the fact.
    """
    conso_dates = sorted(
        e["date"] for e in entries if e["type"] == ENTRY_TYPE_CONSUMPTION
    )
    if not conso_dates:
        return 0
    start = season_start_date(season, season_start_month)
    last = date.fromisoformat(conso_dates[-1])
    reference = today if today is not None else date.today()
    last = max(last, reference)
    return (last - start).days + 1


def _real_days(entries: list[dict[str, Any]], today: date | None = None) -> int:
    """Real elapsed calendar days from the first consumption entry to the
    reference date `today` (defaults to date.today()).

    Unlike _heating_days (which rounds up to full months to keep cost/day and
    cost/month stable), this reflects the actual number of days since
    tracking started, advancing by one every calendar day regardless of
    whether a new entry was logged. Used for display only, never for cost
    calculations.

    The caller controls the reference date via `today` so a CLOSED season
    (browsed via the card's season selector, or any as_of_date-bounded
    query) freezes at its own last relevant date instead of always
    extending all the way to the real calendar date.today() - which used
    to make a past, finished season's displayed day count keep growing
    forever (e.g. 737 "jours de suivi" for a season that ended over a
    year ago), since nothing ever bounded it to that season's own end.
    """
    conso_dates = sorted(
        e["date"] for e in entries if e["type"] == ENTRY_TYPE_CONSUMPTION
    )
    if not conso_dates:
        return 0
    first = date.fromisoformat(conso_dates[0])
    last = date.fromisoformat(conso_dates[-1])
    reference = today if today is not None else date.today()
    last = max(last, reference)
    return (last - first).days + 1


def season_for_date(d: date, season_start_month: int) -> str:
    """Return the season key (e.g. '2025-2026') a given date belongs to."""
    if d.month >= season_start_month:
        return f"{d.year}-{d.year + 1}"
    return f"{d.year - 1}-{d.year}"


def previous_season_key(season: str) -> str:
    """Return the season key immediately preceding the given one (e.g. '2024-2025' -> '2023-2024')."""
    year_start, year_end = (int(part) for part in season.split("-"))
    return f"{year_start - 1}-{year_end - 1}"


def next_season_key(season: str) -> str:
    """Return the season key immediately following the given one (e.g. '2024-2025' -> '2025-2026')."""
    year_start, year_end = (int(part) for part in season.split("-"))
    return f"{year_start + 1}-{year_end + 1}"


def season_start_date(season: str, season_start_month: int) -> date:
    """Return the calendar date a season key starts on."""
    year_start = int(season.split("-")[0])
    return date(year_start, season_start_month, 1)


def _entry_unit(entry: dict[str, Any]) -> str:
    """Return the persisted unit, defaulting legacy entries to bags."""
    return entry.get("unit", "bag")


def _entry_qty_kg(entry: dict[str, Any], default_bag_weight_kg: float) -> float:
    """Return an entry quantity in kg without changing its stored unit."""
    if _entry_unit(entry) == "kg":
        return float(entry.get("qty_kg", 0.0))
    return float(entry.get("qty_bags", 0.0)) * (
        entry.get("bag_weight_kg") or default_bag_weight_kg
    )


class PelletJournal:
    """Owns the persisted journal and exposes computed season totals."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store = Store(
            hass, STORAGE_VERSION, f"suivi_stock_pellet_{entry_id}"
        )
        self._data: dict[str, Any] = {"seasons": {}}

    async def async_load(self) -> None:
        stored = await self._store.async_load()
        if stored:
            self._data = stored
            self._data.setdefault("seasons", {})

    async def _async_save(self) -> None:
        await self._store.async_save(self._data)

    def _season_entries(self, season: str, carry_over: bool = True) -> list[dict[str, Any]]:
        return self._get_season(season, carry_over=carry_over)["entries"]

    def _get_season(self, season: str, carry_over: bool = True) -> dict[str, Any]:
        seasons = self._data["seasons"]
        if season not in seasons:
            if carry_over:
                stock_initial = self._effective_stock_initial(season)
                stock_initial_value = self._effective_stock_initial_value(season)
            else:
                # Bulk historical backfill (CSV import): the season being
                # created is expected to stand on its own, matching an
                # externally-kept record of that season's own purchases/
                # consumption - it must never silently inherit a carry-over
                # from whatever the previous season happens to look like at
                # import time.
                stock_initial = 0.0
                stock_initial_value = 0.0
            seasons[season] = {
                "entries": [],
                "stock_initial": stock_initial,
                "stock_initial_value_eur": stock_initial_value,
            }
        return seasons[season]

    def _effective_stock_initial(self, season: str) -> float:
        """Stock a season starts with, including a preview for seasons
        that don't exist in storage yet.

        A season's stock_initial is only computed and persisted the
        first time it's touched (via _get_season). But a stock-
        sufficiency check for the very first entry about to be logged in
        a brand new season needs to see that value BEFORE the season is
        created - otherwise it always sees 0 and incorrectly rejects a
        legitimate consumption that should inherit stock carried over
        from the previous season (a real reported bug: backfilling
        history season-by-season hit this on the first consumption of a
        season that hadn't had a purchase logged in it yet). This mirrors
        _carry_over_stock's read-only preview without persisting or
        creating anything.
        """
        seasons = self._data.get("seasons", {})
        data = seasons.get(season)
        if data is not None and (data.get("entries") or data.get("stock_initial_manual")):
            return data.get("stock_initial", 0.0)
        return self._carry_over_stock(season)

    def _effective_stock_initial_value(self, season: str) -> float:
        """Euro value carried into a season's starting stock, mirroring
        _effective_stock_initial but for the stock's monetary value
        instead of its bag count. Used to compute a weighted-average
        cost per bag that blends carried-over stock with the season's
        own purchases.

        Seasons created before this value-carryover feature shipped
        have no stored "stock_initial_value_eur" at all. For those,
        backfill a computed value on read (never persisted here, mirrors
        the read-only preview pattern) - but only when the season's own
        bag-side stock_initial is itself a genuine inherited amount
        (nonzero, with a previous season on record to source it from).
        A pre-existing season whose stock_initial is the legacy default
        of 0 must keep a value of 0 too, or bags=0/value>0 would be
        incoherent (implying an infinite price per bag).
        """
        seasons = self._data.get("seasons", {})
        data = seasons.get(season)
        if data is not None and "stock_initial_value_eur" in data:
            return data["stock_initial_value_eur"]
        if data is not None and (data.get("entries") or data.get("stock_initial_manual")):
            stock_initial_bags = data.get("stock_initial", 0.0)
            if not stock_initial_bags:
                return 0.0
            try:
                previous_season = previous_season_key(season)
            except ValueError:
                return 0.0
            if previous_season not in seasons:
                return 0.0
            previous_entries = seasons[previous_season].get("entries", [])
            previous_stock_initial = self._effective_stock_initial(previous_season)
            previous_stock_initial_value = self._effective_stock_initial_value(previous_season)
            return self._fifo_remaining_value(
                previous_entries,
                previous_stock_initial,
                previous_stock_initial_value,
                DEFAULT_BAG_WEIGHT_KG,
            )
        return self._carry_over_stock_value(season)

    def _carry_over_stock(self, season: str) -> float:
        """Auto-carry the previous season's leftover stock into a brand
        new season's starting stock, the first time that season is
        touched (a purchase or consumption is logged in it).

        Only applies when the previous season already exists in storage
        - a season that already existed before this feature shipped
        keeps whatever stock_initial it already has (0, unless set
        explicitly via async_set_stock_initial), since retroactively
        rewriting an already-active season's starting stock could
        silently change numbers the user has already seen and trusted.
        """
        try:
            previous_season = previous_season_key(season)
        except ValueError:
            return 0.0
        if previous_season not in self._data["seasons"]:
            return 0.0
        return self.totals(previous_season)["stock_bags"]

    def _fifo_remaining_value(
        self,
        entries: list[dict[str, Any]],
        stock_initial_bags: float,
        stock_initial_value: float,
        default_bag_weight_kg: float,
    ) -> float:
        """Return the euro value of the stock still on hand once every
        entry has been applied, using FIFO costing: a consumption
        depletes the oldest available bags first - the season's own
        carried-in stock_initial (if any), then purchases in
        chronological order.

        This matches the reference spreadsheet this integration
        replaces: the price of a bag still in the shed is the price
        actually paid for it, not a season-wide average across every
        purchase. A season-wide average wrongly prices ALL remaining
        bags near the average even when what physically remains came
        disproportionately (or entirely) from a single, pricier batch -
        e.g. a cheap 63-bag batch fully consumed first, then 21 bags
        drawn from a pricier 64-bag batch, leaving 43 bags that are
        every one of them from the pricier batch, not a blend of both.
        """
        batches: list[list[float]] = []
        if stock_initial_bags > 1e-9:
            batches.append([stock_initial_bags, stock_initial_value])
        for entry in sorted(
            (e for e in entries if e["type"] == ENTRY_TYPE_PURCHASE),
            key=lambda e: e["date"],
        ):
            qty = _entry_qty_kg(entry, default_bag_weight_kg) / default_bag_weight_kg
            if qty <= 1e-9:
                continue
            batches.append([qty, float(entry.get("price_eur") or 0)])

        to_deplete = sum(
            _entry_qty_kg(e, default_bag_weight_kg) / default_bag_weight_kg
            for e in entries
            if e["type"] == ENTRY_TYPE_CONSUMPTION
        )
        for batch in batches:
            if to_deplete <= 1e-9:
                break
            take = min(batch[0], to_deplete)
            if batch[0] > 1e-9:
                batch[1] -= batch[1] * (take / batch[0])
            batch[0] -= take
            to_deplete -= take

        return max(sum(b[1] for b in batches), 0.0)

    def _carry_over_stock_value(self, season: str) -> float:
        """Auto-carry the previous season's leftover stock VALUE (euros)
        into a brand new season, mirroring _carry_over_stock. Combined
        with the carried bag count, this lets totals() compute a
        weighted-average price per bag across season boundaries instead
        of only ever looking at the current season's own purchases.

        Valued via FIFO (_fifo_remaining_value), not the previous
        season's own blended average - see that method's docstring for
        why a season-wide average misprices carried-over stock.
        """
        try:
            previous_season = previous_season_key(season)
        except ValueError:
            return 0.0
        if previous_season not in self._data["seasons"]:
            return 0.0
        previous_entries = self._data["seasons"][previous_season].get("entries", [])
        previous_stock_initial = self._effective_stock_initial(previous_season)
        previous_stock_initial_value = self._effective_stock_initial_value(previous_season)
        return self._fifo_remaining_value(
            previous_entries,
            previous_stock_initial,
            previous_stock_initial_value,
            DEFAULT_BAG_WEIGHT_KG,
        )

    async def async_add_entry(
        self,
        season: str,
        entry_type: str,
        qty_bags: float | None,
        entry_date: str,
        price_eur: float | None = None,
        bag_weight_kg: float | None = None,
        calorific_value: float | None = None,
        unit: str = "bag",
        qty_kg: float | None = None,
        note: str | None = None,
        poele: str | None = None,
    ) -> None:
        if entry_type in COST_ENTRY_TYPES:
            # Maintenance/entretien entries track a cost and an optional
            # note, not a pellet quantity - they never participate in the
            # stock/bag math (purchase/consumption only), only in
            # totals()'s maintenance_eur/entretien_eur sums.
            if price_eur is None or not math.isfinite(price_eur) or price_eur < 0:
                raise ValueError("Le cout doit etre positif ou nul")
            stored = {
                "type": entry_type,
                "date": entry_date,
                "price_eur": float(price_eur),
                "note": note,
            }
            if poele:
                stored["poele"] = poele
            self._season_entries(season).append(stored)
            await self._async_save()
            return
        if entry_type in DATE_ONLY_ENTRY_TYPES:
            # Nettoyage: evenement pur date + note facultative, jamais de
            # cout ni de quantite - ne doit jamais entrer dans un calcul de
            # stock/consommation/cout (voir totals(), qui ne le somme nulle
            # part), contrairement a maintenance/entretien qui portent un
            # cout obligatoire.
            stored = {
                "type": entry_type,
                "date": entry_date,
                "note": note,
            }
            if poele:
                stored["poele"] = poele
            self._season_entries(season).append(stored)
            await self._async_save()
            return
        if price_eur is not None and (
            not math.isfinite(price_eur) or price_eur < 0
        ):
            # Avant : un prix NaN/infini passait vol.Range(min=0) sans
            # etre rejete (NaN < 0 est toujours faux) et contaminait les
            # totaux de depenses et le cout moyen. On le valide ici, dans
            # le journal lui-meme, pas seulement dans le schema du service.
            raise ValueError("Le prix doit etre un nombre fini, positif ou nul")
        if unit == "kg":
            if qty_kg is None or not math.isfinite(qty_kg) or qty_kg <= 0:
                raise ValueError("La quantité en kg doit être strictement positive")
            stored = {
                "type": entry_type,
                "unit": "kg",
                "qty_kg": float(qty_kg),
                "date": entry_date,
                "price_eur": price_eur,
                "calorific_value": calorific_value,
            }
        else:
            if qty_bags is None or not math.isfinite(qty_bags) or qty_bags <= 0:
                raise ValueError("La quantité en sacs doit être strictement positive")
            stored = {
                "type": entry_type,
                "unit": "bag",
                "qty_bags": float(qty_bags),
                "date": entry_date,
                "price_eur": price_eur,
                "bag_weight_kg": bag_weight_kg,
                "calorific_value": calorific_value,
            }
        # Le poele n'est jamais enregistre sur un achat : le stock reste
        # une quantite unique et partagee, jamais scindee par poele.
        if poele and entry_type == ENTRY_TYPE_CONSUMPTION:
            stored["poele"] = poele
        self._season_entries(season).append(stored)
        await self._async_save()

    def _import_carry_over_values(
        self, season: str, pre_import_seasons: set[str]
    ) -> tuple[float, float]:
        """Return the (stock_bags, stock_value_eur) a season newly
        created during a CSV import should start with.

        Always (0.0, 0.0): a season created by an import must behave
        identically whether that import contains just this one season's
        file or several seasons combined in one "journal d'événements"
        export - otherwise the same season's file produces a different
        final stock depending on what else happened to be imported
        alongside it, which is neither predictable nor something the
        user can reason about from the CSV alone (a real reported
        confusion: importing all 4 seasons at once landed on 216 sacs
        for the current season, while importing only that season's own
        file landed on 106 - same file, same season, two different
        answers). A season's stock always starts at 0 on import; any
        real leftover stock belongs in the file itself (as that season's
        own opening purchase/consumption entries) or set manually via
        async_set_stock_initial, never inferred from an adjacent
        season's end-of-season totals.
        """
        return 0.0, 0.0

    def _propagate_carry_over_forward(
        self, affected: list[str], pre_import_seasons: set[str]
    ) -> None:
        """No-op: kept only as a call site for async_import_entries so a
        future, explicitly-requested carry-over feature has an obvious
        place to live.

        Previously fixed a successor season's stock_initial after a
        historical import filled in (or extended) its predecessor - but
        that is the same inter-season carry-over this import path no
        longer performs at all (see _import_carry_over_values), so
        propagating it forward would silently reintroduce it through a
        different door.
        """
        return

    async def async_import_entries(self, imported: list[dict[str, Any]]) -> None:
        """Atomically append a validated batch of historical entries."""
        from copy import deepcopy

        snapshot = deepcopy(self._data)
        pre_import_seasons = set(snapshot.get("seasons", {}).keys())
        try:
            for item in imported:
                season = item["season"]
                entry_type = item["type"]
                entry_date = str(item["date"])
                date.fromisoformat(entry_date)
                if season not in self._data["seasons"]:
                    # Every season created by an import starts at 0 -
                    # see _import_carry_over_values for why this no
                    # longer varies with what else is in the same
                    # import (combined multi-season file vs that
                    # season's own file imported alone).
                    stock_initial, stock_initial_value = (
                        self._import_carry_over_values(season, pre_import_seasons)
                    )
                    self._data["seasons"][season] = {
                        "entries": [],
                        "stock_initial": stock_initial,
                        "stock_initial_value_eur": stock_initial_value,
                    }
                entries = self._data["seasons"][season]["entries"]
                if entry_type in COST_ENTRY_TYPES:
                    # Maintenance/entretien rows track a cost and an
                    # optional note, never a pellet quantity - same
                    # shape as async_add_entry's equivalent branch, and
                    # they never participate in the stock/bag math below.
                    price = item.get("price_eur")
                    if price is None or not math.isfinite(price) or price < 0:
                        raise ValueError("Le cout doit etre positif ou nul")
                    stored = {
                        "type": entry_type,
                        "date": entry_date,
                        "price_eur": float(price),
                        "note": item.get("note"),
                    }
                    # Preserve a poele association coming from the import
                    # source (e.g. the CSV export's own "Poele" column),
                    # same restriction as async_add_entry: maintenance/
                    # entretien may carry one, purchase/nettoyage never do.
                    poele = item.get("poele")
                    if poele:
                        stored["poele"] = poele
                    entries.append(stored)
                    continue
                if entry_type in DATE_ONLY_ENTRY_TYPES:
                    # Nettoyage: aucune quantite ni cout a valider, meme
                    # logique que async_add_entry.
                    entries.append({
                        "type": entry_type,
                        "date": entry_date,
                        "note": item.get("note"),
                    })
                    continue
                if entry_type not in (ENTRY_TYPE_PURCHASE, ENTRY_TYPE_CONSUMPTION):
                    raise ValueError(f"Type de saisie invalide: {entry_type}")
                unit = item.get("unit", "bag")
                # Le poele n'est jamais enregistre sur un achat (meme regle
                # que async_add_entry) : le stock reste une quantite unique
                # et partagee, jamais scindee par poele.
                poele = item.get("poele") if entry_type == ENTRY_TYPE_CONSUMPTION else None
                if unit == "kg":
                    qty = float(item["qty_kg"])
                    if not math.isfinite(qty) or qty <= 0:
                        raise ValueError("La quantité doit être strictement positive")
                    stored = {
                        "type": entry_type,
                        "unit": "kg",
                        "qty_kg": qty,
                        "date": entry_date,
                        "price_eur": item.get("price_eur"),
                        "calorific_value": item.get("calorific_value"),
                    }
                    if poele:
                        stored["poele"] = poele
                    entries.append(stored)
                else:
                    qty = float(item["qty_bags"])
                    if not math.isfinite(qty) or qty <= 0:
                        raise ValueError("La quantité doit être strictement positive")
                    stored = {
                        "type": entry_type,
                        "unit": "bag",
                        "qty_bags": qty,
                        "date": entry_date,
                        "price_eur": item.get("price_eur"),
                        "bag_weight_kg": item.get("bag_weight_kg"),
                        "calorific_value": item.get("calorific_value"),
                    }
                    if poele:
                        stored["poele"] = poele
                    entries.append(stored)

            affected = sorted({item["season"] for item in imported})
            for season in affected:
                entries = self._data.get("seasons", {}).get(season, {}).get(
                    "entries", []
                )
                if self._minimum_chronological_stock(season, entries) < -1e-9:
                    raise ValueError(
                        f"Import refusé : le stock de la saison {season} "
                        "passerait sous 0 à un moment de l'historique."
                    )
            self._propagate_carry_over_forward(affected, pre_import_seasons)
            await self._async_save()
        except Exception:
            self._data = snapshot
            await self._async_save()
            raise

    async def async_undo_last(self, season: str) -> dict[str, Any] | None:
        entries = self._season_entries(season)
        if not entries:
            # Merely reading _season_entries() above may have auto-
            # vivified an empty season dict in storage (see _get_season)
            # even though nothing was actually removed - prune it back
            # out so a no-op undo can never leave a stray empty season
            # behind.
            self._prune_if_empty(season)
            await self._async_save()
            return None
        removed = entries.pop()
        self._prune_if_empty(season)
        await self._async_save()
        return removed

    async def async_edit_entry(
        self,
        season: str,
        index: int,
        qty_bags: float | None = None,
        price_eur: float | None = None,
        entry_date: str | None = None,
        new_season: str | None = None,
        unit: str | None = None,
        qty_kg: float | None = None,
        note: str | None = None,
        poele: str | None = None,
        clear_poele: bool = False,
    ) -> dict[str, Any] | None:
        entries = self._season_entries(season)
        if index < 0 or index >= len(entries):
            # Same auto-vivification concern as async_undo_last/
            # async_delete_entry: an out-of-range edit must not leave a
            # stray empty season behind.
            self._prune_if_empty(season)
            await self._async_save()
            return None
        entry = entries[index]
        updated = dict(entry)

        if entry["type"] in NON_STOCK_ENTRY_TYPES:
            # No qty/unit concept for these - cost (when applicable), date
            # and note only. Nettoyage (DATE_ONLY_ENTRY_TYPES) never has a
            # price_eur at all - a price_eur passed in for one is ignored
            # rather than silently creating a cost field a pure dated
            # event should never carry.
            if entry_date is not None:
                date.fromisoformat(entry_date)
                updated["date"] = entry_date
            if price_eur is not None and entry["type"] in COST_ENTRY_TYPES:
                if not math.isfinite(price_eur) or price_eur < 0:
                    # Même lacune que celle corrigée dans async_add_entry :
                    # un prix NaN/infini n'était validé que par
                    # vol.Range(min=0) au niveau du schéma du service, qui
                    # laisse passer NaN (NaN < 0 est toujours faux). La
                    # modification d'une saisie entretien/maintenance
                    # n'appliquait pas ce contrôle contrairement à l'ajout.
                    raise ValueError(
                        "Le coût doit être un nombre fini, positif ou nul"
                    )
                updated["price_eur"] = price_eur
            if note is not None:
                updated["note"] = note
            # Le poele n'est jamais enregistre sur un nettoyage, meme via
            # une edition - meme regle qu'async_add_entry et
            # LOG_NETTOYAGE_SCHEMA (evenement pur, jamais associe a un
            # poele specifique). Avant cette verification, editer une
            # saisie nettoyage avec un "poele" non vide le lui affectait
            # quand meme, incoherent avec le modele de donnees (sans
            # impact sur le calcul du stock, puisque nettoyage n'y entre
            # jamais).
            if entry["type"] != ENTRY_TYPE_NETTOYAGE:
                if clear_poele:
                    updated.pop("poele", None)
                elif poele:
                    updated["poele"] = poele
            target_season = (
                new_season
                if (new_season is not None and new_season != season)
                else season
            )
            entry.clear()
            entry.update(updated)
            if target_season != season:
                entries.pop(index)
                self._season_entries(target_season).append(entry)
            self._prune_if_empty(season)
            await self._async_save()
            return entry

        effective_unit = unit if unit is not None else _entry_unit(entry)
        if effective_unit not in ("bag", "kg"):
            raise ValueError("Unité invalide")

        if effective_unit == "kg":
            effective_qty_kg = qty_kg
            if effective_qty_kg is None:
                if unit == "kg":
                    raise ValueError("La quantité en kg est requise")
                effective_qty_kg = _entry_qty_kg(entry, DEFAULT_BAG_WEIGHT_KG)
            if not math.isfinite(effective_qty_kg) or effective_qty_kg <= 0:
                raise ValueError("La quantité en kg doit être strictement positive")
            updated["unit"] = "kg"
            updated["qty_kg"] = float(effective_qty_kg)
            updated.pop("qty_bags", None)
            updated.pop("bag_weight_kg", None)
        else:
            effective_qty_bags = qty_bags
            if effective_qty_bags is None:
                if unit == "bag":
                    effective_qty_bags = (
                        float(entry.get("qty_kg", 0.0)) / DEFAULT_BAG_WEIGHT_KG
                        if _entry_unit(entry) == "kg"
                        else entry.get("qty_bags")
                    )
                else:
                    effective_qty_bags = entry.get("qty_bags")
            if effective_qty_bags is None or not math.isfinite(effective_qty_bags) or effective_qty_bags <= 0:
                raise ValueError("La quantité en sacs doit être strictement positive")
            updated["unit"] = "bag"
            updated["qty_bags"] = float(effective_qty_bags)
            if "bag_weight_kg" not in updated:
                updated["bag_weight_kg"] = DEFAULT_BAG_WEIGHT_KG
            updated.pop("qty_kg", None)

        if entry_date is not None:
            date.fromisoformat(entry_date)
            updated["date"] = entry_date
        if updated["type"] == ENTRY_TYPE_PURCHASE and price_eur is not None:
            if not math.isfinite(price_eur) or price_eur < 0:
                # Même lacune que celle corrigée dans async_add_entry : la
                # modification d'un achat n'appliquait pas le contrôle
                # isfinite/non-négatif appliqué à l'ajout, laissant passer
                # un prix NaN/infini qui contamine les totaux de dépenses
                # et le coût moyen affiché.
                raise ValueError(
                    "Le prix doit être un nombre fini, positif ou nul"
                )
            updated["price_eur"] = price_eur
        # Le poele n'est jamais enregistre sur un achat : le stock reste
        # une quantite unique et partagee, jamais scindee par poele.
        if updated["type"] != ENTRY_TYPE_PURCHASE:
            if clear_poele:
                updated.pop("poele", None)
            elif poele:
                updated["poele"] = poele
        target_season = (
            new_season
            if (new_season is not None and new_season != season)
            else season
        )
        self._assert_edit_keeps_stock_nonnegative(
            season, index, updated, target_season
        )
        entry.clear()
        entry.update(updated)
        if target_season != season:
            entries.pop(index)
            self._season_entries(target_season).append(entry)
        self._prune_if_empty(season)
        await self._async_save()
        return entry

    def _stock_for_entries(
        self, season: str, entries: list[dict[str, Any]]
    ) -> float:
        """Return the final real stock for an exact entries list."""
        purchased_kg = sum(
            _entry_qty_kg(e, DEFAULT_BAG_WEIGHT_KG)
            for e in entries
            if e["type"] == ENTRY_TYPE_PURCHASE
        )
        consumed_kg = sum(
            _entry_qty_kg(e, DEFAULT_BAG_WEIGHT_KG)
            for e in entries
            if e["type"] == ENTRY_TYPE_CONSUMPTION
        )
        return self._effective_stock_initial(season) + (
            purchased_kg - consumed_kg
        ) / DEFAULT_BAG_WEIGHT_KG

    def _minimum_chronological_stock(
        self, season: str, entries: list[dict[str, Any]]
    ) -> float:
        """Return the lowest stock reached when entries are applied by date.

        Purchases on a day are applied before consumptions on that same day,
        matching the service stock check, which evaluates the complete day's
        journal before accepting a consumption.
        """
        stock = self._effective_stock_initial(season)
        minimum = stock
        for entry in sorted(
            entries,
            key=lambda item: (
                item["date"],
                0 if item["type"] == ENTRY_TYPE_PURCHASE else 1,
            ),
        ):
            qty_kg = _entry_qty_kg(entry, DEFAULT_BAG_WEIGHT_KG)
            if entry["type"] == ENTRY_TYPE_PURCHASE:
                stock += qty_kg / DEFAULT_BAG_WEIGHT_KG
            elif entry["type"] == ENTRY_TYPE_CONSUMPTION:
                stock -= qty_kg / DEFAULT_BAG_WEIGHT_KG
            minimum = min(minimum, stock)
        return minimum

    def minimum_stock_around_consumption(
        self, season: str, entry_date: str, qty_kg: float
    ) -> tuple[float, float]:
        """Return the lowest chronological stock (in bags) before and after
        adding a consumption of ``qty_kg`` dated ``entry_date``.

        Lets a caller detect a back-dated consumption that would drive the
        stock below zero at a LATER date (consumptions already logged after
        it), which a stock check evaluated only at ``entry_date`` misses.
        Read-only: nothing is added to the journal.
        """
        entries = list(self._data.get("seasons", {}).get(season, {}).get("entries", []))
        before = self._minimum_chronological_stock(season, entries)
        candidate = {
            "type": ENTRY_TYPE_CONSUMPTION,
            "date": entry_date,
            "unit": "kg",
            "qty_kg": float(qty_kg),
        }
        after = self._minimum_chronological_stock(season, [*entries, candidate])
        return before, after

    def _reference_stock_unit_value(self, season: str) -> float:
        """Return the best available €/bag cost for a manual stock count."""
        data = self._data.get("seasons", {}).get(season, {})
        entries = data.get("entries", [])
        purchased_bags = sum(
            _entry_qty_kg(e, DEFAULT_BAG_WEIGHT_KG) / DEFAULT_BAG_WEIGHT_KG
            for e in entries
            if e["type"] == ENTRY_TYPE_PURCHASE
        )
        spent = sum(
            float(e.get("price_eur") or 0)
            for e in entries
            if e["type"] == ENTRY_TYPE_PURCHASE
        )
        if purchased_bags > 0 and spent >= 0:
            return spent / purchased_bags
        try:
            previous = previous_season_key(season)
        except ValueError:
            return 0.0
        previous_totals = self.totals(previous)
        previous_stock = previous_totals["stock_bags"]
        if previous_stock > 0:
            return previous_totals["stock_value_eur"] / previous_stock
        return 0.0

    def _assert_edit_keeps_stock_nonnegative(
        self,
        source_season: str,
        source_index: int,
        updated_entry: dict[str, Any],
        target_season: str,
    ) -> None:
        """Raise ValueError if replacing entries[source_index] in
        source_season with updated_entry (optionally moved to
        target_season) would newly push, or push further, an affected
        season's real stock below 0 (more consumed than ever
        purchased/started with).

        Only blocks edits that make an affected season's stock strictly
        worse than it already is - an edit on a season whose stock is
        already inconsistent (e.g. legacy data predating this check)
        can still be corrected freely, as long as it doesn't dig the
        hole deeper. Only a brand new log_consumption call was ever
        validated against available stock before this; edit/delete had
        no equivalent check at all.
        """
        seasons = self._data.get("seasons", {})
        source_entries = list(seasons.get(source_season, {}).get("entries", []))
        before_source = self._stock_for_entries(source_season, source_entries)
        del source_entries[source_index]
        if target_season == source_season:
            source_entries.append(updated_entry)
        to_check = {source_season: (before_source, source_entries)}
        if target_season != source_season:
            target_entries = list(
                seasons.get(target_season, {}).get("entries", [])
            )
            before_target = self._stock_for_entries(target_season, target_entries)
            target_entries.append(updated_entry)
            to_check[target_season] = (before_target, target_entries)

        for season_key, (before, entries) in to_check.items():
            after = self._stock_for_entries(season_key, entries)
            before_min = self._minimum_chronological_stock(
                season_key,
                seasons.get(season_key, {}).get("entries", []),
            )
            after_min = self._minimum_chronological_stock(season_key, entries)
            if (
                (after < -1e-9 and after < before - 1e-9)
                or (
                    after_min < -1e-9
                    and after_min < before_min - 1e-9
                )
            ):
                raise ValueError(
                    f"Cette modification ferait passer le stock de la saison "
                    f"{season_key} sous 0 (plus consommé qu'acheté)."
                )

    async def async_delete_entry(
        self, season: str, index: int
    ) -> dict[str, Any] | None:
        entries = self._season_entries(season)
        if index < 0 or index >= len(entries):
            # Merely reading _season_entries() above may have auto-
            # vivified an empty season dict in storage (see _get_season)
            # even though nothing was actually deleted - prune it back
            # out so a stale/duplicate delete call (e.g. a UI that
            # retried after the entry was already removed) can never
            # leave a stray empty season behind.
            self._prune_if_empty(season)
            await self._async_save()
            return None
        self._assert_delete_keeps_stock_nonnegative(season, index)
        removed = entries.pop(index)
        self._prune_if_empty(season)
        await self._async_save()
        return removed

    def _assert_delete_keeps_stock_nonnegative(
        self, season: str, index: int
    ) -> None:
        """Raise ValueError if removing entries[index] would newly push,
        or push further, this season's real stock below 0."""
        entries = list(self._data.get("seasons", {}).get(season, {}).get("entries", []))
        before = self._stock_for_entries(season, entries)
        before_min = self._minimum_chronological_stock(season, entries)
        del entries[index]
        after = self._stock_for_entries(season, entries)
        after_min = self._minimum_chronological_stock(season, entries)
        if (
            (after < -1e-9 and after < before - 1e-9)
            or (after_min < -1e-9 and after_min < before_min - 1e-9)
        ):
            raise ValueError(
                f"Suppression impossible : le stock de la saison {season} "
                "passerait sous 0 (plus consommé qu'acheté sans cette entrée)."
            )

    def _prune_if_empty(self, season: str) -> None:
        """Remove a season's storage entry entirely once it has no
        entries left and no meaningful manual correction either - an
        empty season with no entries and no non-zero manually-set
        stock_initial is indistinguishable from one that never existed,
        so there is no reason to keep cluttering the season list with
        it. A manual correction to a non-zero value (e.g. a physical
        stock count for a season that hasn't started logging entries
        yet) is intentional and kept even with zero entries; a manual
        correction back to exactly 0 (e.g. undoing an earlier bad
        carry-over) carries no more information than never having
        touched the season at all, so it does not block pruning.
        """
        seasons = self._data.get("seasons", {})
        data = seasons.get(season)
        if data is not None and not data.get("entries") and not (
            data.get("stock_initial_manual") and data.get("stock_initial", 0.0) != 0
        ):
            del seasons[season]

    async def async_prune_empty_seasons(self) -> None:
        """One-shot sweep for already-empty, uncorrected seasons left
        over in storage (e.g. from a season that was emptied out before
        this auto-prune behavior existed). Safe to call on every
        startup: a season that fails the prune condition is left
        untouched.
        """
        seasons = self._data.get("seasons", {})
        to_remove = [
            s
            for s, data in seasons.items()
            if not data.get("entries")
            and not (data.get("stock_initial_manual") and data.get("stock_initial", 0.0) != 0)
        ]
        if not to_remove:
            return
        for s in to_remove:
            del seasons[s]
        await self._async_save()

    async def async_delete_season(self, season: str) -> bool:
        """Permanently delete a season and every entry it contains.

        Unlike _prune_if_empty (which only ever removes a season once
        it has naturally become empty on its own), this is an explicit,
        user-requested deletion that can remove a season with real
        entries still in it - used by the card's season-selector trash
        button.

        Does not retroactively fix a successor season's stock_initial
        if that successor had already carried over stock from this
        season before the deletion - the same limitation already
        documented on _carry_over_stock/_propagate_carry_over_forward
        (a season's stock_initial is only ever computed once, at first
        touch, and not automatically revisited afterwards). The caller
        (the delete_season service) is expected to warn the user about
        this when a following season already exists.
        """
        seasons = self._data.get("seasons", {})
        if season not in seasons:
            return False
        del seasons[season]
        await self._async_save()
        return True

    async def async_set_stock_initial(self, season: str, value: float) -> None:
        """Manually (re)set a season's starting stock.

        Used to backfill a season that already existed before the
        stock-carry-over feature shipped, or to correct the
        auto-carried value (e.g. a manual physical stock count).

        Keep the monetary value of the corrected stock consistent with
        the season's current weighted-average cost per bag.
        """
        if not math.isfinite(value) or value < 0:
            # Meme lacune que celle corrigee dans async_add_entry/async_edit_entry :
            # un stock_initial NaN/infini passait vol.Range(min=0) sans etre rejete
            # (NaN < 0 est toujours faux). On le valide ici, dans le journal
            # lui-meme, pas seulement dans le schema du service.
            raise ValueError("Le stock initial doit etre un nombre fini, positif ou nul")
        # Meme garde-fou que pour edit/delete : on refuse une valeur qui ferait
        # passer (ou enfoncerait davantage) le stock de la saison sous 0.
        # Une saison deja incoherente reste corrigeable tant qu'on n'aggrave pas.
        existing_entries = list(
            self._data.get("seasons", {}).get(season, {}).get("entries", [])
        )
        delta = value - self._effective_stock_initial(season)
        before_min = self._minimum_chronological_stock(season, existing_entries)
        after_min = before_min + delta
        if after_min < -1e-9 and after_min < before_min - 1e-9:
            raise ValueError(
                f"Ce stock initial ferait passer le stock de la saison {season} "
                "sous 0 (plus consomme qu'achete)."
            )
        season_data = self._get_season(season)
        old_stock = season_data.get("stock_initial", 0.0)
        old_value = season_data.get(
            "stock_initial_value_eur",
            self._effective_stock_initial_value(season),
        )
        old_unit_value = (
            old_value / old_stock
            if old_stock > 0
            else self._reference_stock_unit_value(season)
        )
        season_data["stock_initial"] = value
        season_data["stock_initial_value_eur"] = round(
            value * old_unit_value, 2
        )
        season_data["stock_initial_manual"] = True
        await self._async_save()

    def totals(
        self,
        season: str,
        as_of_date: str | None = None,
        default_bag_weight_kg: float = DEFAULT_BAG_WEIGHT_KG,
        default_calorific_value: float = DEFAULT_CALORIFIC_VALUE,
        season_start_month: int = DEFAULT_SEASON_START_MONTH,
    ) -> dict[str, float]:
        season_data = self._data.get("seasons", {}).get(season, {})
        entries = season_data.get("entries", [])
        if as_of_date is not None:
            entries = [e for e in entries if e["date"] <= as_of_date]
        stock_initial = self._effective_stock_initial(season)
        purchased_kg = sum(_entry_qty_kg(e, default_bag_weight_kg) for e in entries if e["type"] == ENTRY_TYPE_PURCHASE)
        consumed_kg = sum(_entry_qty_kg(e, default_bag_weight_kg) for e in entries if e["type"] == ENTRY_TYPE_CONSUMPTION)
        purchased = purchased_kg / default_bag_weight_kg
        consumed = consumed_kg / default_bag_weight_kg
        spent = sum((e.get("price_eur") or 0) for e in entries if e["type"] == ENTRY_TYPE_PURCHASE)
        maintenance_eur = sum((e.get("price_eur") or 0) for e in entries if e["type"] == ENTRY_TYPE_MAINTENANCE)
        entretien_eur = sum((e.get("price_eur") or 0) for e in entries if e["type"] == ENTRY_TYPE_ENTRETIEN)
        consumed_kwh = sum(_entry_qty_kg(e, default_bag_weight_kg) * (e.get("calorific_value") or default_calorific_value) for e in entries if e["type"] == ENTRY_TYPE_CONSUMPTION)
        real_days_reference = (
            date.fromisoformat(as_of_date) if as_of_date is not None else None
        )
        days = _heating_days(
            entries, season, season_start_month, today=real_days_reference
        )
        real_days = _real_days(entries, today=real_days_reference)
        stock_initial_value = self._effective_stock_initial_value(season)
        # Moyenne ponderee sur le stock reporte + les achats de la
        # saison, pas seulement les achats de la saison : sans stock_initial
        # et stock_initial_value ici, un sac reporte a 6,09 EUR/sac puis un
        # nouvel achat a 6,67 EUR/sac affichait 6,67 EUR au lieu de la vraie
        # moyenne ponderee 6,44 EUR sur l'ensemble du stock actuel.
        total_bags_for_avg = stock_initial + purchased
        total_kg_for_avg = stock_initial * default_bag_weight_kg + purchased_kg
        total_value_for_avg = stock_initial_value + spent
        avg_price_per_bag = (
            total_value_for_avg / total_bags_for_avg if total_bags_for_avg > 0 else 0.0
        )
        avg_price_per_kg = (
            total_value_for_avg / total_kg_for_avg if total_kg_for_avg > 0 else 0.0
        )
        stock_bags_raw = stock_initial + purchased - consumed
        stock_kg = max(stock_initial * default_bag_weight_kg + purchased_kg - consumed_kg, 0)
        if stock_bags_raw < 0:
            _LOGGER.warning(
                "Stock incoherent pour la saison %s : %.2f sac(s) manquant(s)",
                season, -stock_bags_raw,
            )
        return {
            "purchased_bags": purchased,
            "consumed_bags": consumed,
            "stock_bags": max(stock_bags_raw, 0),
            "stock_bags_raw": round(stock_bags_raw, 2),
            "stock_initial_bags": stock_initial,
            "stock_initial_value_eur": round(stock_initial_value, 2),
            "avg_price_per_bag": round(avg_price_per_bag, 4),
            "avg_price_per_kg": round(avg_price_per_kg, 6),
            "stock_value_eur": round(
                self._fifo_remaining_value(
                    entries, stock_initial, stock_initial_value, default_bag_weight_kg
                ),
                2,
            ),
            "spent_eur": round(spent, 2),
            "maintenance_eur": round(maintenance_eur, 2),
            "entretien_eur": round(entretien_eur, 2),
            "days_logged": days,
            "real_days_logged": real_days,
            "consumed_kg": round(consumed_kg, 2),
            "purchased_kg": round(purchased_kg, 2),
            "stock_kg": round(stock_kg, 2),
            "consumed_kwh": round(consumed_kwh, 2),
        }

    def totals_by_device(
        self,
        season: str,
        poele: str,
        as_of_date: str | None = None,
        default_bag_weight_kg: float = DEFAULT_BAG_WEIGHT_KG,
        default_calorific_value: float = DEFAULT_CALORIFIC_VALUE,
    ) -> dict[str, float]:
        """Return consumption/maintenance totals filtered to one poele.

        Scoped deliberately to consumption + maintenance/entretien only:
        purchases and stock stay a single shared figure across every poele
        (see totals()), never split or duplicated per device. Entries with
        no "poele" tag (the overwhelming majority, for anyone not using
        this feature) are excluded here - they only count in the global
        totals() above, until retroactively assigned via edit_entry.
        """
        season_data = self._data.get("seasons", {}).get(season, {})
        entries = season_data.get("entries", [])
        if as_of_date is not None:
            entries = [e for e in entries if e["date"] <= as_of_date]
        entries = [e for e in entries if e.get("poele") == poele]
        consumed_kg = sum(
            _entry_qty_kg(e, default_bag_weight_kg)
            for e in entries
            if e["type"] == ENTRY_TYPE_CONSUMPTION
        )
        consumed = consumed_kg / default_bag_weight_kg
        consumed_kwh = sum(
            _entry_qty_kg(e, default_bag_weight_kg)
            * (e.get("calorific_value") or default_calorific_value)
            for e in entries
            if e["type"] == ENTRY_TYPE_CONSUMPTION
        )
        maintenance_eur = sum(
            (e.get("price_eur") or 0)
            for e in entries
            if e["type"] == ENTRY_TYPE_MAINTENANCE
        )
        entretien_eur = sum(
            (e.get("price_eur") or 0)
            for e in entries
            if e["type"] == ENTRY_TYPE_ENTRETIEN
        )
        return {
            "consumed_bags": round(consumed, 2),
            "consumed_kg": round(consumed_kg, 2),
            "consumed_kwh": round(consumed_kwh, 2),
            "maintenance_eur": round(maintenance_eur, 2),
            "entretien_eur": round(entretien_eur, 2),
        }

    def last_entry(self, season: str) -> dict[str, Any] | None:
        entries = self._data.get("seasons", {}).get(season, {}).get("entries", [])
        return entries[-1] if entries else None

    def entries(self, season: str) -> list[dict[str, Any]]:
        return list(self._data.get("seasons", {}).get(season, {}).get("entries", []))

    def seasons(self) -> list[str]:
        return sorted(self._data.get("seasons", {}).keys())
