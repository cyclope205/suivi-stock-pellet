"""Suivi des obligations annuelles : entretien du poele et ramonage.

Volontairement separe du journal (PelletJournal) : ces dates sont saisies a
la main, sans cout et sans entree d'historique, donc elles ne peuvent
jamais modifier le stock, les depenses, les totaux ni l'export CSV.

Pour chaque poele (ou "" quand un seul poele / aucun nom n'est configure)
et chaque type d'obligation (entretien, ramonage), on retient la date de la
derniere intervention. L'echeance est calculee : date + 12 mois.
"""
from __future__ import annotations

import calendar
import logging
import math
from datetime import date, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    OBLIGATION_KIND_ENTRETIEN,
    OBLIGATION_KIND_RAMONAGE,
    OBLIGATION_KINDS,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)

STATE_OK = "ok"
STATE_SOON = "soon"
STATE_OVERDUE = "overdue"

NOTIFICATION_TITLE = "Obligation annuelle"

KIND_LABELS = {
    OBLIGATION_KIND_ENTRETIEN: "Entretien du poêle",
    OBLIGATION_KIND_RAMONAGE: "Ramonage",
}

# Bornes de securite sur la date saisie : add_months() ne doit jamais
# deborder de l'intervalle supporte par datetime.date.
_MIN_YEAR = 1900
_MAX_YEAR = 2200

# Informations facultatives (entreprise, note, cout) : purement indicatives,
# jamais utilisees dans l'echeance, les couleurs, le journal ni les totaux.
_MAX_TEXT = 200
_MAX_COST = 10_000_000
DETAIL_FIELDS = ("company", "note", "cost")
# Indicateur : le prix de cette intervention est inclus dans celui de l'autre
# (meme entreprise, prix global). Stocke a part de DETAIL_FIELDS.
COST_INCLUDED_KEY = "cost_included"


def clean_details(details: dict[str, Any]) -> dict[str, Any]:
    """Valide les informations facultatives ; leve ValueError si invalides.

    Une cle absente n'est pas touchee ; "" / None efface le champ.
    """
    cleaned: dict[str, Any] = {}
    for key in ("company", "note"):
        if key in details:
            value = details[key]
            text = "" if value is None else str(value).strip()
            if len(text) > _MAX_TEXT:
                raise ValueError(f"Texte trop long (maximum {_MAX_TEXT} caractères)")
            cleaned[key] = text
    if "cost" in details:
        value = details["cost"]
        if value is None or value == "":
            cleaned["cost"] = None
        else:
            try:
                cost = float(value)
            except (TypeError, ValueError) as err:
                raise ValueError("Coût invalide") from err
            if not math.isfinite(cost) or cost < 0 or cost > _MAX_COST:
                raise ValueError("Coût invalide")
            cleaned["cost"] = round(cost, 2)
    if COST_INCLUDED_KEY in details:
        included = details[COST_INCLUDED_KEY]
        if not isinstance(included, bool):
            raise ValueError("Valeur « prix inclus » invalide")
        cleaned[COST_INCLUDED_KEY] = included
        if included:
            # Prix inclus dans l'autre intervention : pas de prix propre.
            cleaned["cost"] = None
    return cleaned


def add_months(d: date, months: int) -> date:
    """Return d shifted by a number of months, clamping the day to month end."""
    index = d.year * 12 + (d.month - 1) + months
    year, month_index = divmod(index, 12)
    month = month_index + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def next_due_date(last_done: date) -> date:
    """Echeance = 12 mois apres la derniere intervention."""
    return add_months(last_done, 12)


def obligation_state(last_done: date, today: date) -> str:
    """Return ok / soon / overdue for an obligation done on last_done.

    ok      : les 11 premiers mois (jusqu'a un mois avant l'echeance)
    soon    : le dernier mois, jour de l'echeance inclus
    overdue : des le lendemain de l'echeance
    """
    due = next_due_date(last_done)
    if today > due:
        return STATE_OVERDUE
    if today >= add_months(due, -1):
        return STATE_SOON
    return STATE_OK


def _parse_iso(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    if not _MIN_YEAR <= parsed.year <= _MAX_YEAR:
        return None
    return parsed


def active_poeles(poeles: list[str] | None) -> list[str]:
    """Poeles a afficher/notifier : la liste si >= 2 noms, sinon [""]."""
    names = list(poeles or [])
    return names if len(names) >= 2 else [""]


def normalize_notify_targets(value: Any) -> list[str]:
    """Cibles de notification appareil : liste, ou ancienne chaine unique.

    Accepte l'ancien format (une chaine `notify.xxx`) pour ne rien perdre
    des options deja enregistrees. Doublons et valeurs vides sont retires.
    """
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        return []
    targets: list[str] = []
    for item in value:
        text = str(item).strip() if item else ""
        if text and "." in text and text not in targets:
            targets.append(text)
    return targets


class ObligationManager:
    """Dates d'obligations annuelles et marqueurs de notification."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._hass = hass
        self._store: Store = Store(
            hass, STORAGE_VERSION, f"suivi_stock_pellet_obligations_{entry_id}"
        )
        self._data: dict[str, Any] = {
            "dates": {},
            "notified": {},
            "details": {},
            "poeles": None,
        }

    async def async_load(self) -> None:
        stored = await self._store.async_load()
        if not isinstance(stored, dict):
            return
        dates: dict[str, dict[str, str]] = {}
        raw_dates = stored.get("dates")
        if isinstance(raw_dates, dict):
            for poele, kinds in raw_dates.items():
                if not isinstance(poele, str) or not isinstance(kinds, dict):
                    continue
                for kind, iso in kinds.items():
                    parsed = _parse_iso(iso)
                    if kind in OBLIGATION_KINDS and parsed is not None:
                        dates.setdefault(poele, {})[kind] = parsed.isoformat()
        notified: dict[str, str] = {}
        raw_notified = stored.get("notified")
        if isinstance(raw_notified, dict):
            notified = {
                key: value
                for key, value in raw_notified.items()
                if isinstance(key, str) and isinstance(value, str)
            }
        seen = stored.get("poeles")
        if not (isinstance(seen, list) and all(isinstance(n, str) for n in seen)):
            seen = None
        details: dict[str, dict[str, dict[str, Any]]] = {}
        raw_details = stored.get("details")
        if isinstance(raw_details, dict):
            for poele, kinds in raw_details.items():
                if not isinstance(poele, str) or not isinstance(kinds, dict):
                    continue
                for kind, info in kinds.items():
                    if kind not in OBLIGATION_KINDS or not isinstance(info, dict):
                        continue
                    try:
                        cleaned = clean_details(
                            {
                                k: info[k]
                                for k in (*DETAIL_FIELDS, COST_INCLUDED_KEY)
                                if k in info
                            }
                        )
                    except ValueError:
                        continue
                    if any(
                        v is True or (v is not False and v not in (None, ""))
                        for v in cleaned.values()
                    ):
                        details.setdefault(poele, {})[kind] = cleaned
        self._data = {
            "dates": dates,
            "notified": notified,
            "details": details,
            "poeles": seen,
        }

    async def async_sync_poeles(self, poeles: list[str] | None) -> None:
        """Reporte les dates quand la liste des poeles change.

        - 1 poele (ou aucun) -> 2 poeles ou plus : les dates saisies sans
          nom passent au premier poele de la liste.
        - meme nombre de poeles, un nom change a la meme position
          (renommage) : les dates suivent le nouveau nom.
        Les autres changements ne deplacent rien.
        """
        new = list(poeles or [])
        old = self._data.get("poeles")
        self._data["poeles"] = new
        if old is None:
            # Premier lancement avec cette version : rien a reporter.
            await self._store.async_save(self._data)
            return
        moves: dict[str, str] = {}
        if len(old) < 2 and len(new) >= 2:
            moves[""] = new[0]
        elif len(old) >= 2 and len(old) == len(new):
            for before, after in zip(old, new):
                if before != after and before not in new:
                    moves[before] = after
        for src, dst in moves.items():
            if src in self._data["dates"] and dst not in self._data["dates"]:
                self._data["dates"][dst] = self._data["dates"].pop(src)
                if src in self._data["details"] and dst not in self._data["details"]:
                    self._data["details"][dst] = self._data["details"].pop(src)
                for key in list(self._data["notified"]):
                    name, _, kind = key.rpartition("|")
                    if name == src:
                        self._data["notified"][f"{dst}|{kind}"] = self._data[
                            "notified"
                        ].pop(key)
        await self._store.async_save(self._data)

    def get_date(self, poele: str, kind: str) -> date | None:
        return _parse_iso(self._data["dates"].get(poele or "", {}).get(kind))

    async def async_set_date(
        self,
        poele: str,
        kind: str,
        value: date | None,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Set (or clear, with None) a last-done date; reset its notification.

        details (company, note, cost) : informations indicatives enregistrees a
        cote de la date. Une cle absente est conservee, "" / None l'efface ;
        effacer la date efface aussi ces informations.
        """
        if kind not in OBLIGATION_KINDS:
            raise ValueError(f"Type d'obligation inconnu : {kind}")
        poele = poele or ""
        if value is not None and not _MIN_YEAR <= value.year <= _MAX_YEAR:
            raise ValueError("Date hors limites")
        cleaned = clean_details(details or {})
        previous = self._data["dates"].get(poele, {}).get(kind)
        by_kind = self._data["dates"].setdefault(poele, {})
        if value is None:
            by_kind.pop(kind, None)
            if not by_kind:
                self._data["dates"].pop(poele, None)
            info_by_kind = self._data["details"].get(poele, {})
            info_by_kind.pop(kind, None)
            if not info_by_kind:
                self._data["details"].pop(poele, None)
        else:
            by_kind[kind] = value.isoformat()
            if cleaned:
                info = self._data["details"].setdefault(poele, {}).setdefault(
                    kind, {"company": "", "note": "", "cost": None}
                )
                info.update(cleaned)
        # Une date modifiee ou effacee annule la notification deja envoyee :
        # l'echeance change, elle sera recalculee au prochain controle. Un
        # simple ajout d'informations (meme date) ne relance rien.
        if value is None or value.isoformat() != previous:
            self._data["notified"].pop(f"{poele}|{kind}", None)
        await self._store.async_save(self._data)

    def get_cost_included(self, poele: str, kind: str) -> bool:
        info = self._data["details"].get(poele or "", {}).get(kind) or {}
        return info.get(COST_INCLUDED_KEY) is True

    def get_details(self, poele: str, kind: str) -> dict[str, Any]:
        info = self._data["details"].get(poele or "", {}).get(kind) or {}
        return {
            "company": info.get("company") or "",
            "note": info.get("note") or "",
            "cost": info.get("cost"),
        }

    def rows(self, today: date, poeles: list[str] | None) -> list[dict[str, Any]]:
        """Une ligne par poele et par type, pour la carte."""
        result: list[dict[str, Any]] = []
        for poele in active_poeles(poeles):
            for kind in OBLIGATION_KINDS:
                last = self.get_date(poele, kind)
                row: dict[str, Any] = {
                    "poele": poele,
                    "kind": kind,
                    "label": KIND_LABELS[kind],
                    "date": None,
                    "next_due": None,
                    "state": None,
                    "days_left": None,
                    **self.get_details(poele, kind),
                    "cost_included": self.get_cost_included(poele, kind),
                }
                if last is not None:
                    due = next_due_date(last)
                    row["date"] = last.isoformat()
                    row["next_due"] = due.isoformat()
                    row["state"] = obligation_state(last, today)
                    row["days_left"] = (due - today).days
                result.append(row)
        return result

    async def async_check_notifications(
        self,
        today: date,
        notify_days: int,
        notify_service: str | list[str] | None,
        poeles: list[str] | None,
    ) -> int:
        """Send each due notification once; return how many were sent.

        Une notification part des que today >= echeance - notify_days, tant
        qu'elle n'a pas deja ete envoyee pour cette echeance. Un controle
        manque (Home Assistant eteint) est donc rattrape au suivant.
        """
        sent = 0
        for poele in active_poeles(poeles):
            for kind in OBLIGATION_KINDS:
                last = self.get_date(poele, kind)
                if last is None:
                    continue
                due = next_due_date(last)
                key = f"{poele}|{kind}"
                if self._data["notified"].get(key) == due.isoformat():
                    continue
                if today < due - timedelta(days=max(0, int(notify_days))):
                    continue
                if await self._async_send(poele, kind, due, today, notify_service):
                    self._data["notified"][key] = due.isoformat()
                    sent += 1
        if sent:
            await self._store.async_save(self._data)
        return sent

    def _message(self, poele: str, kind: str, due: date, today: date) -> str:
        who = f" ({poele})" if poele else ""
        label = f"{KIND_LABELS[kind]}{who}"
        days = (due - today).days
        if days < 0:
            return f"{label} : échéance dépassée depuis le {due:%d/%m/%Y}."
        if days == 0:
            return f"{label} : échéance aujourd'hui ({due:%d/%m/%Y})."
        plural = "s" if days > 1 else ""
        return (
            f"{label} : à prévoir avant le {due:%d/%m/%Y} "
            f"(dans {days} jour{plural})."
        )

    async def _async_send(
        self,
        poele: str,
        kind: str,
        due: date,
        today: date,
        notify_service: str | list[str] | None,
    ) -> bool:
        """Send the persistent notification and the optional device one.

        Retourne True si au moins un canal a reussi : l'echeance est alors
        marquee comme notifiee. Un echec est journalise, jamais propage.
        """
        message = self._message(poele, kind, due, today)
        delivered = False
        try:
            await self._hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "title": NOTIFICATION_TITLE,
                    "message": message,
                    "notification_id": f"suivi_stock_pellet_obligation_{poele}_{kind}",
                },
                blocking=True,
            )
            delivered = True
        except Exception:  # noqa: BLE001
            _LOGGER.warning(
                "Notification persistante impossible pour %s", message, exc_info=True
            )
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
                    # Cible de type entite notify (ex. Telegram) : pas de
                    # service dedie, on passe par notify.send_message.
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
                    "Notification %s impossible pour %s",
                    target,
                    message,
                    exc_info=True,
                )
        return delivered
