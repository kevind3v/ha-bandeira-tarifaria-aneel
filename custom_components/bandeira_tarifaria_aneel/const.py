"""Constants for the Bandeira Tarifária ANEEL integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "bandeira_tarifaria_aneel"
NAME: Final = "Bandeira Tarifária ANEEL"
ATTRIBUTION: Final = "Dados abertos da ANEEL (dadosabertos.aneel.gov.br)"

API_URL: Final = "https://dadosabertos.aneel.gov.br/api/3/action/datastore_search"
RESOURCE_ID: Final = "0591b8f6-fe54-437b-b72b-1aa2efd46e42"
DATASET_URL: Final = "https://dadosabertos.aneel.gov.br/dataset/bandeiras-tarifarias"

TARIFF_RESOURCE_ID: Final = "fcf2906c-7c32-4b9b-a637-054e7a5234f4"

CONF_DISTRIBUTOR: Final = "distribuidora"
CONF_ICMS_MODE: Final = "icms_modo"
CONF_ICMS: Final = "icms"
CONF_PIS_COFINS: Final = "pis_cofins"
NO_DISTRIBUTOR: Final = "nenhuma"
ICMS_MODE_INFORM: Final = "informar"
ICMS_MODE_NONE: Final = "sem_icms"

CONF_INTERVAL: Final = "intervalo_horas"
DEFAULT_INTERVAL: Final = 12
MIN_INTERVAL: Final = 1
MAX_INTERVAL: Final = 24

# Keep showing the last known flag while ANEEL is down, up to this long.
STALE_AFTER: Final = timedelta(hours=72)

EVENT_FLAG_CHANGED: Final = f"{DOMAIN}_alterada"

# ANEEL name (normalized: lowercase, no accents) -> state key.
FLAG_KEYS: Final = {
    "verde": "verde",
    "amarela": "amarela",
    "vermelha p1": "vermelha_p1",
    "vermelha patamar 1": "vermelha_p1",
    "vermelha p2": "vermelha_p2",
    "vermelha patamar 2": "vermelha_p2",
    "escassez hidrica": "escassez_hidrica",
}
FLAG_OPTIONS: Final = [
    "verde",
    "amarela",
    "vermelha_p1",
    "vermelha_p2",
    "escassez_hidrica",
]
FLAG_COLORS: Final = {
    "verde": "#2e7d32",
    "amarela": "#f9a825",
    "vermelha_p1": "#e53935",
    "vermelha_p2": "#b71c1c",
    "escassez_hidrica": "#4a148c",
}
