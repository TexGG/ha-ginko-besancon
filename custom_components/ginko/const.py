"""Constants for the Ginko integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "ginko"

BASE_URL: Final = "https://api.ginko.voyage"
REQUEST_TIMEOUT: Final = 10

CONF_STOPS: Final = "stops"
CONF_STOP_NAMES: Final = "stop_names"
CONF_NB_DEPARTURES: Final = "nb_departures"
CONF_SCAN_INTERVAL: Final = "scan_interval"

DEFAULT_NB_DEPARTURES: Final = 2
MIN_NB_DEPARTURES: Final = 1
MAX_NB_DEPARTURES: Final = 5  # the API silently falls back to 2 above 5

DEFAULT_SCAN_INTERVAL: Final = 60
MIN_SCAN_INTERVAL: Final = 30
MAX_SCAN_INTERVAL: Final = 3600

ATTRIBUTION: Final = "Données Ginko / Grand Besançon Métropole (licence ODbL)"

# typeDeTemps values returned by /TR/getTempsLieu.do
TIME_TYPE_WAIT: Final = 0
TIME_TYPE_SCHEDULE: Final = 1
TIME_TYPE_TEXT: Final = 2
