"""Sensor platform for Suivi Stock Pellet."""
from __future__ import annotations

from datetime import date as date_cls, datetime
import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DEFAULT_BAG_QTY,
    CONF_CALORIFIC_VALUE,
    CONF_DISPLAY_UNIT,
    CONF_SEASON_START_MONTH,
    DEFAULT_BAG_WEIGHT_KG,
    DEFAULT_BAG_QTY,
    DEFAULT_CALORIFIC_VALUE,
    DEFAULT_DISPLAY_UNIT,
    DEFAULT_SEASON_START_MONTH,
    DOMAIN,
)
from .journal import PelletJournal, season_for_date

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    journal: PelletJournal = hass.data[DOMAIN][entry.entry_id]

    async_add_entities(
        [
            PelletStockSensor(entry, journal),
            PelletConsumedKgSensor(entry, journal),
            PelletConsumedEnergySensor(entry, journal),
            PelletPurchasedSensor(entry, journal),
            PelletSpentSensor(entry, journal),
            PelletDaysUsedSensor(entry, journal),
            PelletEnergyPriceSensor(entry, journal),
        ]
    )


class _BasePelletSensor(SensorEntity):
    """Common behaviour: recompute on journal change, no polling."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(
        self, entry: ConfigEntry, journal: PelletJournal, key: str, name: str
    ) -> None:
        self._entry = entry
        self._journal = journal
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title or "Suivi Stock Pellet",
            manufacturer="cyclope205",
            model="Suivi Stock Pellet",
        )

    @property
    def _season(self) -> str:
        start_month = self._entry.options.get(
            CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH
        )
        return season_for_date(dt_util.now().date(), start_month)

    @property
    def _season_start_month(self) -> int:
        return self._entry.options.get(
            CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH
        )

    @property
    def _season_start(self) -> datetime:
        """Start of the current season, as a tz-aware local midnight.

        Used as `last_reset` by the TOTAL-class accumulator sensors, so
        Home Assistant's long-term statistics correctly zero out at each
        season boundary instead of guessing from value decreases (which
        can also happen mid-season from a historical entry correction,
        not just a real season reset).
        """
        start_month = self._entry.options.get(
            CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH
        )
        year_start = int(self._season.split("-")[0])
        return dt_util.start_of_local_day(date_cls(year_start, start_month, 1))

    @property
    def _bag_weight(self) -> float:
        return DEFAULT_BAG_WEIGHT_KG

    @property
    def _calorific_value(self) -> float:
        return self._entry.options.get(CONF_CALORIFIC_VALUE, DEFAULT_CALORIFIC_VALUE)

    async def async_added_to_hass(self) -> None:
        signal = f"suivi_stock_pellet_update_{self._entry.entry_id}"
        self.async_on_remove(
            async_dispatcher_connect(self.hass, signal, self._handle_update)
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    def _base_attrs(self) -> dict:
        # Stable marker the Lovelace card uses to find this entity, immune to
        # entity_id changes caused by renaming the friendly name / slugification.
        return {"suivi_stock_pellet_key": self._key}


class PelletStockSensor(_BasePelletSensor):
    _attr_icon = "mdi:silo"
    _attr_native_unit_of_measurement = "kg"
    _attr_suggested_display_precision = 1

    def __init__(self, entry: ConfigEntry, journal: PelletJournal) -> None:
        super().__init__(entry, journal, "stock", "Stock")

    @property
    def native_value(self) -> float:
        totals = self._journal.totals(
            self._season,
            as_of_date=dt_util.now().date().isoformat(),
            default_bag_weight_kg=self._bag_weight,
            season_start_month=self._season_start_month,
        )
        return round(totals["stock_kg"], 1)

    @property
    def extra_state_attributes(self) -> dict:
        totals = self._journal.totals(
            self._season, as_of_date=dt_util.now().date().isoformat(), season_start_month=self._season_start_month
        )
        last = self._journal.last_entry(self._season)
        attrs = self._base_attrs()
        attrs.update(
            {
                "entry_id": self._entry.entry_id,
                "stock_sacs": totals["stock_bags"],
                "saison": self._season,
                "poids_sac_kg": self._bag_weight,
                "default_bag_qty": self._entry.options.get(
                    CONF_DEFAULT_BAG_QTY, DEFAULT_BAG_QTY
                ),
                "derniere_saisie": _summarize_entry(last),
                "mois_debut_saison": self._entry.options.get(
                    CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH
                ),
                "unite_affichage": self._entry.options.get(
                    CONF_DISPLAY_UNIT, DEFAULT_DISPLAY_UNIT
                ),
            }
        )
        return attrs


class PelletConsumedKgSensor(_BasePelletSensor):
    _attr_icon = "mdi:fire"
    _attr_native_unit_of_measurement = "kg"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 1

    def __init__(self, entry: ConfigEntry, journal: PelletJournal) -> None:
        super().__init__(entry, journal, "consomme_kg", "Consommé")

    @property
    def last_reset(self) -> datetime:
        return self._season_start

    @property
    def native_value(self) -> float:
        totals = self._journal.totals(
            self._season,
            as_of_date=dt_util.now().date().isoformat(),
            default_bag_weight_kg=self._bag_weight,
            default_calorific_value=self._calorific_value,
            season_start_month=self._season_start_month,
        )
        return round(totals["consumed_kg"], 1)

    @property
    def extra_state_attributes(self) -> dict:
        totals = self._journal.totals(
            self._season, as_of_date=dt_util.now().date().isoformat(), season_start_month=self._season_start_month
        )
        attrs = self._base_attrs()
        attrs.update({"consomme_sacs": totals["consumed_bags"], "saison": self._season})
        return attrs


class PelletConsumedEnergySensor(_BasePelletSensor):
    _attr_icon = "mdi:lightning-bolt"
    _attr_native_unit_of_measurement = "kWh"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 1

    def __init__(self, entry: ConfigEntry, journal: PelletJournal) -> None:
        super().__init__(entry, journal, "consomme_kwh", "Énergie consommée")

    @property
    def last_reset(self) -> datetime:
        return self._season_start

    @property
    def native_value(self) -> float:
        totals = self._journal.totals(
            self._season,
            as_of_date=dt_util.now().date().isoformat(),
            default_bag_weight_kg=self._bag_weight,
            default_calorific_value=self._calorific_value,
            season_start_month=self._season_start_month,
        )
        return round(totals["consumed_kwh"], 1)

    @property
    def extra_state_attributes(self) -> dict:
        attrs = self._base_attrs()
        attrs.update(
            {
                "saison": self._season,
                "pouvoir_calorifique_kwh_par_kg": self._calorific_value,
            }
        )
        return attrs


class PelletPurchasedSensor(_BasePelletSensor):
    _attr_icon = "mdi:truck-delivery"
    _attr_native_unit_of_measurement = "kg"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 1

    def __init__(self, entry: ConfigEntry, journal: PelletJournal) -> None:
        super().__init__(entry, journal, "achete_kg", "Acheté")

    @property
    def last_reset(self) -> datetime:
        return self._season_start

    @property
    def native_value(self) -> float:
        totals = self._journal.totals(
            self._season,
            as_of_date=dt_util.now().date().isoformat(),
            default_bag_weight_kg=self._bag_weight,
            season_start_month=self._season_start_month,
        )
        return round(totals["purchased_kg"], 1)

    @property
    def extra_state_attributes(self) -> dict:
        totals = self._journal.totals(
            self._season, as_of_date=dt_util.now().date().isoformat(), season_start_month=self._season_start_month
        )
        attrs = self._base_attrs()
        attrs.update({"achete_sacs": totals["purchased_bags"], "saison": self._season})
        return attrs


class PelletSpentSensor(_BasePelletSensor):
    _attr_icon = "mdi:currency-eur"
    _attr_native_unit_of_measurement = "EUR"
    _attr_suggested_display_precision = 2

    def __init__(self, entry: ConfigEntry, journal: PelletJournal) -> None:
        super().__init__(entry, journal, "depense", "Dépensé")

    @property
    def native_value(self) -> float:
        return self._journal.totals(
            self._season, as_of_date=dt_util.now().date().isoformat(), season_start_month=self._season_start_month
        )["spent_eur"]

    @property
    def extra_state_attributes(self) -> dict:
        attrs = self._base_attrs()
        attrs.update({"saison": self._season})
        return attrs


class PelletDaysUsedSensor(_BasePelletSensor):
    _attr_icon = "mdi:calendar-check"
    _attr_native_unit_of_measurement = "j"

    def __init__(self, entry: ConfigEntry, journal: PelletJournal) -> None:
        super().__init__(entry, journal, "jours_utilisation", "Jours chauffés")

    @property
    def native_value(self) -> int:
        return self._journal.totals(
            self._season, as_of_date=dt_util.now().date().isoformat(), season_start_month=self._season_start_month
        )["days_logged"]

    @property
    def extra_state_attributes(self) -> dict:
        attrs = self._base_attrs()
        attrs.update({"saison": self._season})
        return attrs


def energy_price_eur_per_kwh(totals: dict, default_calorific_value: float) -> float | None:
    """Prix du kWh de granules, en EUR/kWh, ou None s'il est indeterminable.

    Meme base que la tuile "Cout consomme" de la carte : prix moyen
    pondere du kg (avg_price_per_kg, deja calcule par totals()). Le pouvoir
    calorifique est celui effectivement utilise pour l'energie consommee
    (consumed_kwh / consumed_kg), de sorte que consomme_kwh x ce prix
    redonne consomme_kg x avg_price_per_kg, a l'arrondi pres : totals()
    arrondit deja ses valeurs (2 et 6 decimales) et le prix est arrondi a
    4 decimales, soit un ecart d'au plus 0,00005 EUR par kWh consomme
    (environ 0,1 EUR pour 2 000 kWh). Sans consommation, on retombe sur le
    pouvoir calorifique de la config.
    """
    price_per_kg = totals.get("avg_price_per_kg") or 0
    if price_per_kg <= 0:
        return None
    consumed_kg = totals.get("consumed_kg") or 0
    consumed_kwh = totals.get("consumed_kwh") or 0
    if consumed_kg > 0 and consumed_kwh > 0:
        calorific = consumed_kwh / consumed_kg
    else:
        calorific = default_calorific_value
    if not calorific or calorific <= 0:
        return None
    return round(price_per_kg / calorific, 4)


class PelletEnergyPriceSensor(_BasePelletSensor):
    """Prix du kWh de granules (EUR/kWh), pour le suivi des couts du
    tableau de bord Energie (entite de prix actuel, a associer au capteur
    "Energie consommee")."""

    _attr_icon = "mdi:cash-multiple"
    _attr_native_unit_of_measurement = "EUR/kWh"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 4

    def __init__(self, entry: ConfigEntry, journal: PelletJournal) -> None:
        super().__init__(entry, journal, "prix_kwh", "Prix du kWh")

    @property
    def native_value(self) -> float | None:
        totals = self._journal.totals(
            self._season,
            as_of_date=dt_util.now().date().isoformat(),
            default_bag_weight_kg=self._bag_weight,
            default_calorific_value=self._calorific_value,
            season_start_month=self._season_start_month,
        )
        return energy_price_eur_per_kwh(totals, self._calorific_value)

    @property
    def extra_state_attributes(self) -> dict:
        attrs = self._base_attrs()
        attrs.update({"saison": self._season})
        return attrs


_ENTRY_TYPE_LABELS_FR = {
    "consumption": "Consommation",
    "purchase": "Achat",
    "maintenance": "Maintenance",
    "entretien": "Entretien",
    "nettoyage": "Nettoyage",
}


def _summarize_entry(entry: dict | None) -> str | None:
    if not entry:
        return None
    label = _ENTRY_TYPE_LABELS_FR.get(entry["type"], entry["type"])
    if entry["type"] not in ("consumption", "purchase"):
        # maintenance/entretien/nettoyage : ni sacs ni kg, juste la date
        # (+ un cout pour maintenance/entretien, jamais pour nettoyage).
        return f"{label} : {entry['date']}"
    if entry.get("unit") == "kg":
        return f"{label} : {entry.get('qty_kg', 0)} kg le {entry['date']}"
    return f"{label} : {entry.get('qty_bags', 0)} sac(s) le {entry['date']}"
