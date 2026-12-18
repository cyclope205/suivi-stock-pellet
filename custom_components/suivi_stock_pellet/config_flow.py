"""Config flow for Suivi Stock Pellet."""
from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .obligations import normalize_notify_targets
from .const import (
    CONF_BAG_PRICE,
    CONF_BAG_WEIGHT_KG,
    CONF_DEFAULT_BAG_QTY,
    CONF_CALORIFIC_VALUE,
    CONF_DISPLAY_UNIT,
    CONF_NETTOYAGE_REMINDER_BAGS,
    CONF_NETTOYAGE_REMINDER_DAYS,
    CONF_OBLIGATION_NOTIFY_DAYS,
    CONF_OBLIGATION_NOTIFY_SERVICE,
    CONF_POELES,
    CONF_PRICE_PER_KG,
    CONF_SEASON_START_MONTH,
    DEFAULT_BAG_PRICE,
    DEFAULT_BAG_WEIGHT_KG,
    DEFAULT_BAG_QTY,
    DEFAULT_CALORIFIC_VALUE,
    DEFAULT_DISPLAY_UNIT,
    DEFAULT_NETTOYAGE_REMINDER_BAGS,
    DEFAULT_NETTOYAGE_REMINDER_DAYS,
    DEFAULT_OBLIGATION_NOTIFY_DAYS,
    DEFAULT_PRICE_PER_KG,
    DEFAULT_SEASON_START_MONTH,
    DOMAIN,
)

_NOTIFY_SERVICE_RE = re.compile(r"^notify\.[a-z0-9_]+$")
# Sont proposes : les telephones (application mobile Home Assistant, services
# notify.mobile_app_<appareil>) et les entites notify (ex. Telegram). Les
# enceintes et autres services notify ne sont pas listes.
_NOTIFY_DEVICE_PREFIX = "mobile_app_"


def notify_service_choices_for(
    hass: Any, current: list[str] | str | None = None
) -> list[str]:
    """Appareils mobiles a notifier disponibles sur cette installation.

    Les cibles deja enregistrees sont conservees meme si elles ne sont plus
    disponibles, pour ne pas les perdre en validant le formulaire.
    """
    try:
        services = hass.services.async_services().get("notify", {})
    except AttributeError:
        services = {}
    names = [
        f"notify.{name}" for name in services if name.startswith(_NOTIFY_DEVICE_PREFIX)
    ]
    # Entites notify (ex. Telegram) : pas de service dedie, elles sont
    # appelees via notify.send_message au moment de l'envoi.
    try:
        entities = [state.entity_id for state in hass.states.async_all("notify")]
    except AttributeError:
        entities = []
    names = sorted(set(names) | set(entities))
    for target in normalize_notify_targets(current):
        if target not in names:
            names.append(target)
    return names


def parse_poeles(raw: str | None) -> list[str]:
    """Parse the free-text, comma-separated "poeles" field into a clean list.

    Empty/blank entries are dropped, surrounding whitespace is stripped,
    and case-insensitive duplicates are removed (keeping the first spelling
    seen) so the same physical poele can't end up listed twice under two
    slightly different typings.
    """
    if not raw:
        return []
    seen: set[str] = set()
    result: list[str] = []
    for part in raw.split(","):
        name = part.strip()
        if not name:
            continue
        key = name.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(name)
    return result


DISPLAY_UNIT_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=["bag", "kg"],
        translation_key="display_unit",
        mode="list",
    )
)


def _unit_schema(default: str) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_DISPLAY_UNIT, default=default
            ): DISPLAY_UNIT_SELECTOR,
        }
    )


def _details_schema(
    *,
    display_unit: str,
    bag_price: float,
    price_per_kg: float,
    calorific_value: float,
    season_start_month: int,
    default_bag_qty: int,
    poeles_text: str = "",
    with_obligation: bool = False,
    obligation_notify_days: int = DEFAULT_OBLIGATION_NOTIFY_DAYS,
    obligation_notify_service: list[str] | None = None,
    nettoyage_reminder_bags: float = DEFAULT_NETTOYAGE_REMINDER_BAGS,
    nettoyage_reminder_days: int = DEFAULT_NETTOYAGE_REMINDER_DAYS,
    notify_service_choices: list[str] | None = None,
) -> vol.Schema:
    price_key = CONF_BAG_PRICE if display_unit == "bag" else CONF_PRICE_PER_KG
    price_default = bag_price if display_unit == "bag" else price_per_kg
    notify_service_choices = notify_service_choices or []
    obligation_fields: dict[Any, Any] = {}
    if with_obligation:
        # Reglages de notification de l'"Obligation annuelle" : proposes
        # uniquement dans les options (jamais a la creation initiale).
        obligation_fields = {
            vol.Optional(
                CONF_OBLIGATION_NOTIFY_DAYS, default=obligation_notify_days
            ): vol.All(vol.Coerce(int), vol.Range(min=0, max=365)),
            vol.Optional(
                CONF_OBLIGATION_NOTIFY_SERVICE,
                description={"suggested_value": obligation_notify_service or []},
            ): SelectSelector(
                SelectSelectorConfig(
                    options=notify_service_choices,
                    mode=SelectSelectorMode.DROPDOWN,
                    multiple=True,
                    custom_value=False,
                )
            ),
            # Rappel de nettoyage courant : optionnel, 0 = desactive. Le
            # premier seuil atteint (sacs ou jours) declenche l'alerte.
            vol.Optional(
                CONF_NETTOYAGE_REMINDER_BAGS, default=nettoyage_reminder_bags
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=1000)),
            vol.Optional(
                CONF_NETTOYAGE_REMINDER_DAYS, default=nettoyage_reminder_days
            ): vol.All(vol.Coerce(int), vol.Range(min=0, max=365)),
        }
    return vol.Schema(
        {
            vol.Required(
                price_key, default=price_default
            ): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Required(
                CONF_CALORIFIC_VALUE, default=calorific_value
            ): vol.All(vol.Coerce(float), vol.Range(min=0.1)),
            vol.Required(
                CONF_SEASON_START_MONTH, default=season_start_month
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=12)),
            vol.Required(
                CONF_DEFAULT_BAG_QTY, default=default_bag_qty
            ): vol.All(vol.Coerce(int), vol.Range(min=1)),
            # Facultatif, vide par defaut : tant qu'il y a moins de 2 noms,
            # aucun selecteur "poele" n'apparait ailleurs dans l'integration.
            vol.Optional(
                CONF_POELES, default=poeles_text
            ): str,
            **obligation_fields,
        }
    )


def _season_end_month(start_month: int) -> int:
    """Return the month immediately preceding the configured season start."""
    return 12 if start_month == 1 else start_month - 1


def _month_name(month: int) -> str:
    names = [
        "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
        "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
    ]
    return names[month - 1]


class SuiviStockPelletConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Suivi Stock Pellet."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._display_unit = user_input[CONF_DISPLAY_UNIT]
            return await self.async_step_details()

        return self.async_show_form(
            step_id="user",
            data_schema=_unit_schema(DEFAULT_DISPLAY_UNIT),
        )

    async def async_step_details(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            options = dict(user_input)
            options[CONF_BAG_WEIGHT_KG] = DEFAULT_BAG_WEIGHT_KG
            options[CONF_DISPLAY_UNIT] = self._display_unit
            options[CONF_POELES] = parse_poeles(options.get(CONF_POELES))
            if self._display_unit == "kg":
                options.setdefault(
                    CONF_BAG_PRICE,
                    DEFAULT_PRICE_PER_KG * options[CONF_BAG_WEIGHT_KG],
                )
            return self.async_create_entry(
                title="Granulés", data={}, options=options
            )

        return self.async_show_form(
            step_id="details",
            data_schema=_details_schema(
                display_unit=self._display_unit,
                bag_price=DEFAULT_BAG_PRICE,
                price_per_kg=DEFAULT_PRICE_PER_KG,
                calorific_value=DEFAULT_CALORIFIC_VALUE,
                season_start_month=DEFAULT_SEASON_START_MONTH,
                default_bag_qty=DEFAULT_BAG_QTY,
            ),
            description_placeholders={
                "start_month": _month_name(DEFAULT_SEASON_START_MONTH),
                "end_month": _month_name(_season_end_month(DEFAULT_SEASON_START_MONTH)),
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        return SuiviStockPelletOptionsFlow()


class SuiviStockPelletOptionsFlow(config_entries.OptionsFlow):
    """Handle options for Suivi Stock Pellet."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        current = self.config_entry.options

        if user_input is not None:
            self._display_unit = user_input[CONF_DISPLAY_UNIT]
            return await self.async_step_details()

        return self.async_show_form(
            step_id="init",
            data_schema=_unit_schema(
                current.get(CONF_DISPLAY_UNIT, DEFAULT_DISPLAY_UNIT)
            ),
        )

    async def async_step_details(self, user_input: dict[str, Any] | None = None):
        current = self.config_entry.options
        errors: dict[str, str] = {}

        if user_input is not None:
            old_start_month = current.get(
                CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH
            )
            if (
                user_input.get(CONF_SEASON_START_MONTH) != old_start_month
                and self._journal_has_data()
            ):
                errors["base"] = "season_start_month_locked"
            elif not self._valid_notify_service(
                user_input.get(CONF_OBLIGATION_NOTIFY_SERVICE)
            ):
                errors[CONF_OBLIGATION_NOTIFY_SERVICE] = "invalid_notify_service"
            else:
                options = dict(current)
                options.update(user_input)
                # Liste videe par l'utilisateur : la cle est absente de la
                # saisie, on efface donc explicitement les anciennes cibles.
                if CONF_OBLIGATION_NOTIFY_SERVICE not in user_input:
                    options[CONF_OBLIGATION_NOTIFY_SERVICE] = []
                options[CONF_BAG_WEIGHT_KG] = DEFAULT_BAG_WEIGHT_KG
                options[CONF_DISPLAY_UNIT] = self._display_unit
                options[CONF_POELES] = parse_poeles(options.get(CONF_POELES))
                options[CONF_OBLIGATION_NOTIFY_SERVICE] = normalize_notify_targets(
                    options.get(CONF_OBLIGATION_NOTIFY_SERVICE)
                )
                if self._display_unit == "kg":
                    options.setdefault(
                        CONF_PRICE_PER_KG,
                        current.get(
                            CONF_PRICE_PER_KG,
                            current.get(
                                CONF_BAG_PRICE, DEFAULT_BAG_PRICE
                            ) / options[CONF_BAG_WEIGHT_KG],
                        ),
                    )
                return self.async_create_entry(title="", data=options)

        old_bag_price = current.get(CONF_BAG_PRICE, DEFAULT_BAG_PRICE)
        old_price_per_kg = current.get(
            CONF_PRICE_PER_KG,
            old_bag_price / DEFAULT_BAG_WEIGHT_KG,
        )
        return self.async_show_form(
            step_id="details",
            data_schema=_details_schema(
                display_unit=self._display_unit,
                bag_price=old_bag_price,
                price_per_kg=old_price_per_kg,
                calorific_value=current.get(
                    CONF_CALORIFIC_VALUE, DEFAULT_CALORIFIC_VALUE
                ),
                season_start_month=current.get(
                    CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH
                ),
                default_bag_qty=current.get(
                    CONF_DEFAULT_BAG_QTY, DEFAULT_BAG_QTY
                ),
                poeles_text=", ".join(current.get(CONF_POELES, []) or []),
                with_obligation=True,
                obligation_notify_days=current.get(
                    CONF_OBLIGATION_NOTIFY_DAYS, DEFAULT_OBLIGATION_NOTIFY_DAYS
                ),
                obligation_notify_service=normalize_notify_targets(
                    current.get(CONF_OBLIGATION_NOTIFY_SERVICE)
                ),
                nettoyage_reminder_bags=current.get(
                    CONF_NETTOYAGE_REMINDER_BAGS, DEFAULT_NETTOYAGE_REMINDER_BAGS
                ),
                nettoyage_reminder_days=current.get(
                    CONF_NETTOYAGE_REMINDER_DAYS, DEFAULT_NETTOYAGE_REMINDER_DAYS
                ),
                notify_service_choices=notify_service_choices_for(
                    self.hass,
                    current.get(CONF_OBLIGATION_NOTIFY_SERVICE),
                ),
            ),
            description_placeholders={
                "start_month": _month_name(current.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)),
                "end_month": _month_name(_season_end_month(current.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH))),
            },
            errors=errors,
        )

    @staticmethod
    def _valid_notify_service(value: Any) -> bool:
        """Vide (pas de notification appareil) ou cibles de la forme notify.xxx."""
        if isinstance(value, str):
            value = [value]
        return all(
            bool(_NOTIFY_SERVICE_RE.match(str(item).strip()))
            for item in (value or [])
            if str(item).strip()
        )

    def _journal_has_data(self) -> bool:
        """Whether this entry's journal already has any season with logged entries."""
        journal = self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id)
        return bool(journal.seasons()) if journal is not None else False
