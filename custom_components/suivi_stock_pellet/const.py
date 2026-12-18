"""Constants for the Suivi Stock Pellet integration."""

DOMAIN = "suivi_stock_pellet"

CONF_BAG_WEIGHT_KG = "bag_weight_kg"
CONF_DEFAULT_BAG_QTY = "default_bag_qty"
CONF_BAG_PRICE = "bag_price"
CONF_PRICE_PER_KG = "price_per_kg"
CONF_CALORIFIC_VALUE = "calorific_value_kwh_per_kg"
CONF_SEASON_START_MONTH = "season_start_month"
CONF_DISPLAY_UNIT = "display_unit"
# Liste de noms de poeles, saisie en texte libre separe par des virgules
# (ex: "Poele salon, Poele chambre"), vide par defaut. Tant qu'elle contient
# moins de 2 noms, aucun selecteur "poele" n'apparait nulle part (formulaires
# de saisie, edition, config de la carte) : zero impact pour l'utilisateur
# a un seul poele.
CONF_POELES = "poeles"

DEFAULT_BAG_WEIGHT_KG = 15.0
DEFAULT_BAG_QTY = 1
DEFAULT_BAG_PRICE = 6.5
DEFAULT_PRICE_PER_KG = DEFAULT_BAG_PRICE / DEFAULT_BAG_WEIGHT_KG
DEFAULT_CALORIFIC_VALUE = 4.8
DEFAULT_SEASON_START_MONTH = 9
DEFAULT_DISPLAY_UNIT = "bag"

STORAGE_VERSION = 1

UNIT_BAG = "bag"
UNIT_KG = "kg"

SERVICE_LOG_CONSUMPTION = "log_consumption"
SERVICE_LOG_PURCHASE = "log_purchase"
SERVICE_UNDO_LAST_ENTRY = "undo_last_entry"
SERVICE_EDIT_ENTRY = "edit_entry"
SERVICE_DELETE_ENTRY = "delete_entry"
SERVICE_SET_STOCK_INITIAL = "set_stock_initial"
SERVICE_DELETE_SEASON = "delete_season"
SERVICE_LOG_MAINTENANCE = "log_maintenance"
SERVICE_LOG_ENTRETIEN = "log_entretien"
SERVICE_LOG_NETTOYAGE = "log_nettoyage"
SERVICE_EXPORT_CSV = "export_csv"
SERVICE_SET_OBLIGATION = "set_obligation"

# "Obligation annuelle" : date de derniere intervention (entretien du poele,
# ramonage) saisie a la main, stockee a part du journal (aucun cout, aucune
# saisie d'historique). Echeance = date + 12 mois, notification X jours avant.
CONF_OBLIGATION_NOTIFY_DAYS = "obligation_notify_days"
CONF_OBLIGATION_NOTIFY_SERVICE = "obligation_notify_service"
DEFAULT_OBLIGATION_NOTIFY_DAYS = 30
OBLIGATION_KIND_ENTRETIEN = "entretien"
OBLIGATION_KIND_RAMONAGE = "ramonage"
OBLIGATION_KINDS = (OBLIGATION_KIND_ENTRETIEN, OBLIGATION_KIND_RAMONAGE)
# Heure locale du controle quotidien des notifications.
OBLIGATION_CHECK_HOUR = 8
# "Rappel de nettoyage courant" : optionnel, desactive par defaut (0 = seuil
# inactif). Seuil en sacs brules et/ou en jours depuis le dernier nettoyage ;
# le premier atteint declenche l'alerte. Memes cibles de notification que
# l'obligation annuelle (CONF_OBLIGATION_NOTIFY_SERVICE).
CONF_NETTOYAGE_REMINDER_BAGS = "nettoyage_reminder_bags"
CONF_NETTOYAGE_REMINDER_DAYS = "nettoyage_reminder_days"
DEFAULT_NETTOYAGE_REMINDER_BAGS = 0
DEFAULT_NETTOYAGE_REMINDER_DAYS = 0
# Cle hass.data des gestionnaires d'obligations, par entree. Distincte de
# hass.data[DOMAIN] : ce dernier ne contient que des PelletJournal et le code
# existant (ws_api, options flow) itere dessus tel quel.
OBLIGATIONS_DATA_KEY = f"{DOMAIN}_obligations"

ATTR_QTY_BAGS = "qty_bags"
ATTR_QTY_KG = "qty_kg"
ATTR_UNIT = "unit"
ATTR_PRICE_EUR = "price_eur"
ATTR_DATE = "date"
ATTR_INDEX = "index"
ATTR_STOCK_INITIAL_BAGS = "stock_initial_bags"
ATTR_STOCK_INITIAL_KG = "stock_initial_kg"
ATTR_NOTE = "note"
ATTR_DATE_FROM = "date_from"
ATTR_DATE_TO = "date_to"
ATTR_TYPES = "types"
# Tag facultatif sur une entree de consommation/maintenance/entretien pour
# distinguer le poele concerne, quand plusieurs sont configures (CONF_POELES).
# Jamais present sur un achat ou un stock initial : le stock reste unique,
# partage entre tous les poeles.
ATTR_POELE = "poele"

ENTRY_TYPE_CONSUMPTION = "consumption"
ENTRY_TYPE_PURCHASE = "purchase"
ENTRY_TYPE_MAINTENANCE = "maintenance"
ENTRY_TYPE_ENTRETIEN = "entretien"
# Nettoyage : evenement date pur (note facultative), sans quantite ni cout.
# Il n'intervient jamais dans le stock, la consommation ou les depenses.
ENTRY_TYPE_NETTOYAGE = "nettoyage"
