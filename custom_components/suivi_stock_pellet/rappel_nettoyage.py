"""Rappel de nettoyage courant (cendrier, brasero, vitre) : optionnel.

Desactive par defaut : tant qu'aucun seuil n'est regle (valeur 0), rien n'est
calcule, rien n'est notifie et la carte n'affiche rien de plus.

Le rappel ne modifie jamais le journal : il le lit seulement. Un nettoyage est
un evenement date (voir ENTRY_TYPE_NETTOYAGE) ; le compteur repart donc de
zero tout seul des qu'un nettoyage est enregistre, par le bouton existant.

Regles de calcul, par poele :
- reference : date du dernier nettoyage de ce poele ; un nettoyage saisi sans
  poele compte pour tous les poeles (impossible de savoir lequel) ;
- consommation comptee : entrees de consommation datees APRES cette date
  (celles du jour du nettoyage comptent comme avant le nettoyage) ;
- avec 2 poeles ou plus, seules les consommations etiquetees de ce poele
  comptent, comme pour les totaux par poele existants ; avec 1 poele ou
  aucun, toute la consommation compte ;
- aucun nettoyage enregistre : pas de reference, donc aucune alerte.
Le premier seuil atteint (sacs/kg ou jours) declenche l'alerte.
"""
from __future__ import annotations

import logging
import math
from datetime import date
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    DEFAULT_BAG_WEIGHT_KG,
    ENTRY_TYPE_CONSUMPTION,
    ENTRY_TYPE_NETTOYAGE,
    STORAGE_VERSION,
)
from .journal import PelletJournal, _entry_qty_kg
from .obligations import active_poeles, normalize_notify_targets

_LOGGER = logging.getLogger(__name__)

NOTIFICATION_TITLE = "Nettoyage du poêle"

REASON_BAGS = "bags"
REASON_DAYS = "days"


def clean_threshold(value: Any) -> float:
    """Seuil saisi : nombre fini >= 0, sinon 0 (desactive)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(number) or number < 0:
        return 0.0
    return number


def reminder_enabled(bags_threshold: Any, days_threshold: Any) -> bool:
    """Le rappel est actif des qu'un des deux seuils est strictement positif."""
    return clean_threshold(bags_threshold) > 0 or clean_threshold(days_threshold) > 0


def _parse(iso: Any) -> date | None:
    try:
        return date.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None


def compute_status(
    journal: PelletJournal,
    poele: str,
    today: date,
    bags_threshold: Any,
    days_threshold: Any,
    multi_poele: bool,
    bag_weight_kg: float = DEFAULT_BAG_WEIGHT_KG,
) -> dict[str, Any]:
    """Etat du rappel pour un poele ("" = poele unique ou aucun nom).

    Lecture seule du journal. multi_poele : 2 poeles ou plus configures.
    """
    bags_limit = clean_threshold(bags_threshold)
    days_limit = clean_threshold(days_threshold)
    weight = bag_weight_kg if bag_weight_kg and bag_weight_kg > 0 else DEFAULT_BAG_WEIGHT_KG

    entries: list[dict[str, Any]] = []
    for season in journal.seasons():
        entries.extend(journal.entries(season))

    last_clean: date | None = None
    for entry in entries:
        if entry.get("type") != ENTRY_TYPE_NETTOYAGE:
            continue
        tag = entry.get("poele") or ""
        if multi_poele and tag and tag != poele:
            continue
        parsed = _parse(entry.get("date"))
        if parsed is not None and (last_clean is None or parsed > last_clean):
            last_clean = parsed

    status: dict[str, Any] = {
        "poele": poele,
        "enabled": reminder_enabled(bags_limit, days_limit),
        "last_clean": last_clean.isoformat() if last_clean else None,
        "bags_threshold": bags_limit,
        "days_threshold": days_limit,
        "bags_since": 0.0,
        "kg_since": 0.0,
        "days_since": None,
        "due": False,
        "reason": None,
    }
    if last_clean is None:
        return status

    kg_since = 0.0
    for entry in entries:
        if entry.get("type") != ENTRY_TYPE_CONSUMPTION:
            continue
        if multi_poele and entry.get("poele") != poele:
            continue
        parsed = _parse(entry.get("date"))
        if parsed is None or parsed <= last_clean:
            continue
        kg_since += _entry_qty_kg(entry, weight)

    bags_since = kg_since / weight
    days_since = max(0, (today - last_clean).days)
    status["kg_since"] = round(kg_since, 2)
    status["bags_since"] = round(bags_since, 2)
    status["days_since"] = days_since
    if bags_limit > 0 and bags_since >= bags_limit:
        status["due"] = True
        status["reason"] = REASON_BAGS
    elif days_limit > 0 and days_since >= days_limit:
        status["due"] = True
        status["reason"] = REASON_DAYS
    return status


def statuses(
    journal: PelletJournal,
    poeles: list[str] | None,
    today: date,
    bags_threshold: Any,
    days_threshold: Any,
    bag_weight_kg: float = DEFAULT_BAG_WEIGHT_KG,
) -> list[dict[str, Any]]:
    """Un etat par poele a afficher ; liste vide si le rappel est desactive."""
    if not reminder_enabled(bags_threshold, days_threshold):
        return []
    names = active_poeles(poeles)
    multi = names != [""]
    return [
        compute_status(
            journal, name, today, bags_threshold, days_threshold, multi, bag_weight_kg
        )
        for name in names
    ]


class NettoyageReminder:
    """Envoie la notification une seule fois par cycle de nettoyage.

    Le marqueur memorise, par poele, la date du nettoyage de reference pour
    laquelle l'alerte a deja ete envoyee : il survit aux redemarrages, et un
    nouveau nettoyage (nouvelle reference) rearme le rappel.
    """

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._hass = hass
        self._store: Store = Store(
            hass, STORAGE_VERSION, f"suivi_stock_pellet_nettoyage_rappel_{entry_id}"
        )
        self._notified: dict[str, str] = {}
        # Poeles dont la notification persistante est deja presente depuis
        # le demarrage de Home Assistant (elles ne survivent pas a un
        # redemarrage, contrairement au marqueur ci-dessus).
        self._shown: set[str] = set()

    async def async_load(self) -> None:
        stored = await self._store.async_load()
        raw = stored.get("notified") if isinstance(stored, dict) else None
        if isinstance(raw, dict):
            self._notified = {
                k: v for k, v in raw.items() if isinstance(k, str) and isinstance(v, str)
            }

    async def async_check(
        self,
        journal: PelletJournal,
        poeles: list[str] | None,
        today: date,
        bags_threshold: Any,
        days_threshold: Any,
        notify_service: str | list[str] | None,
        bag_weight_kg: float = DEFAULT_BAG_WEIGHT_KG,
    ) -> int:
        """Notifie chaque poele dont un seuil est atteint, une fois par cycle."""
        sent = 0
        changed = False
        current = statuses(
            journal, poeles, today, bags_threshold, days_threshold, bag_weight_kg
        )
        # Un poele qui n'est plus en alerte (nouveau nettoyage) est rearme.
        due_keys = {s["poele"] for s in current if s["due"]}
        for key in list(self._notified):
            if key not in due_keys:
                del self._notified[key]
                self._shown.discard(key)
                changed = True
        for status in current:
            if not status["due"]:
                continue
            key = status["poele"]
            if self._notified.get(key) == status["last_clean"]:
                # Deja notifie pour ce cycle (appareils compris). Apres un
                # redemarrage la notification persistante a disparu : on la
                # recree une fois, sans renvoyer de notification appareil.
                if key not in self._shown and await self._async_send(
                    status, notify_service, persistent_only=True
                ):
                    self._shown.add(key)
                continue
            if await self._async_send(status, notify_service):
                self._notified[key] = status["last_clean"]
                self._shown.add(key)
                changed = True
                sent += 1
        if changed:
            await self._store.async_save({"notified": self._notified})
        return sent

    @staticmethod
    def message(status: dict[str, Any]) -> str:
        who = f" ({status['poele']})" if status["poele"] else ""
        if status["reason"] == REASON_BAGS:
            since = (
                f"{status['bags_since']:g} sac(s) brûlé(s) depuis le dernier nettoyage"
            )
        else:
            since = f"{status['days_since']} jour(s) depuis le dernier nettoyage"
        return f"Nettoyage du poêle{who} à prévoir : {since}."

    async def _async_send(
        self,
        status: dict[str, Any],
        notify_service: str | list[str] | None,
        persistent_only: bool = False,
    ) -> bool:
        """Notification persistante + cibles facultatives, comme les obligations.

        Retourne True si au moins un canal a reussi. Un echec est journalise,
        jamais propage.
        """
        message = self.message(status)
        delivered = False
        try:
            await self._hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "title": NOTIFICATION_TITLE,
                    "message": message,
                    "notification_id": (
                        f"suivi_stock_pellet_nettoyage_{status['poele'] or 'poele'}"
                    ),
                },
                blocking=True,
            )
            delivered = True
        except Exception:  # noqa: BLE001
            _LOGGER.warning(
                "Notification persistante impossible pour %s", message, exc_info=True
            )
        if persistent_only:
            return delivered
        for target in normalize_notify_targets(notify_service):
            domain, _, service = target.partition(".")
            try:
                if self._hass.services.has_service(domain, service):
                    await self._hass.services.async_call(
                        domain,
                        service,
                        {"title": NOTIFICATION_TITLE, "message": message},
                        blocking=True,
                    )
                elif domain == "notify":
                    await self._hass.services.async_call(
                        "notify",
                        "send_message",
                        {
                            "entity_id": target,
                            "title": NOTIFICATION_TITLE,
                            "message": message,
                        },
                        blocking=True,
                    )
                else:
                    _LOGGER.warning("Cible de notification introuvable : %s", target)
                    continue
                delivered = True
            except Exception:  # noqa: BLE001
                _LOGGER.warning(
                    "Notification %s impossible pour %s", target, message, exc_info=True
                )
        return delivered
