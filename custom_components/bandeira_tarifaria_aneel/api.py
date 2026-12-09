"""Client for the ANEEL open data API (tariff flags).

Kept free of Home Assistant imports so it can be tested on its own.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date
import logging
from typing import Any
import unicodedata

import aiohttp

from .const import API_URL, FLAG_KEYS, RESOURCE_ID

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = 30
RETRY_DELAYS = (5, 15)


class AneelError(Exception):
    """ANEEL API could not be reached or returned unusable data."""


@dataclass(frozen=True, slots=True)
class FlagRecord:
    """One month of tariff flag data."""

    competence: date
    name: str
    key: str | None
    surcharge_mwh: float
    published: date | None

    @property
    def surcharge_kwh(self) -> float:
        """Additional charge in R$/kWh (ANEEL publishes R$/MWh)."""
        return round(self.surcharge_mwh / 1000, 5)

    @property
    def competence_str(self) -> str:
        """Reference month as YYYY-MM."""
        return self.competence.strftime("%Y-%m")

    def as_dict(self) -> dict[str, Any]:
        """Serializable view (diagnostics, events)."""
        return {
            "competencia": self.competence_str,
            "bandeira": self.key,
            "bandeira_nome": self.name,
            "adicional_mwh": self.surcharge_mwh,
            "adicional_kwh": self.surcharge_kwh,
            "atualizado_aneel": self.published.isoformat() if self.published else None,
        }


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.lower().split())


def flag_key(name: str) -> str | None:
    """Map an ANEEL flag name to a state key (None if unknown)."""
    return FLAG_KEYS.get(_normalize(name))


def parse_decimal(text: str | float | int | None) -> float:
    """Parse ANEEL decimals like ',00', '18,85' or '1.234,56'."""
    if text is None or text == "":
        return 0.0
    if isinstance(text, (int, float)):
        return float(text)
    return float(text.strip().replace(".", "").replace(",", "."))


def _parse_date(text: str | None) -> date | None:
    if not text:
        return None
    return date.fromisoformat(text[:10])


def parse_record(raw: dict[str, Any]) -> FlagRecord:
    """Build a FlagRecord from one API record."""
    competence = _parse_date(raw.get("DatCompetencia"))
    name = (raw.get("NomBandeiraAcionada") or "").strip()
    if competence is None or not name:
        raise AneelError(f"Registro incompleto: {raw}")
    key = flag_key(name)
    if key is None:
        _LOGGER.warning("Bandeira desconhecida retornada pela ANEEL: %s", name)
    return FlagRecord(
        competence=competence,
        name=name,
        key=key,
        surcharge_mwh=parse_decimal(raw.get("VlrAdicionalBandeira")),
        published=_parse_date(raw.get("DatGeracaoConjuntoDados")),
    )


def parse_response(payload: Any) -> list[FlagRecord]:
    """Parse a datastore_search response, newest month first."""
    if not isinstance(payload, dict) or not payload.get("success"):
        raise AneelError("A API da ANEEL respondeu sem sucesso")
    raw_records = (payload.get("result") or {}).get("records") or []
    try:
        records = [parse_record(raw) for raw in raw_records]
    except (TypeError, ValueError) as err:
        raise AneelError(f"Resposta da ANEEL em formato inesperado: {err}") from err
    if not records:
        raise AneelError("A API da ANEEL não retornou nenhuma bandeira")
    return sorted(records, key=lambda r: r.competence, reverse=True)


class AneelClient:
    """Fetches the latest tariff flags."""

    def __init__(self, session: aiohttp.ClientSession, *, attempts: int = 3) -> None:
        self._session = session
        self._attempts = max(1, attempts)

    async def async_get_latest(self, count: int = 3) -> list[FlagRecord]:
        """Return the most recent `count` months, newest first."""
        params = {
            "resource_id": RESOURCE_ID,
            "limit": str(count),
            "sort": "DatCompetencia desc",
        }
        last_error: Exception | None = None
        for attempt in range(self._attempts):
            try:
                async with self._session.get(
                    API_URL,
                    params=params,
                    timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
                ) as resp:
                    resp.raise_for_status()
                    payload = await resp.json(content_type=None)
                return parse_response(payload)
            except (aiohttp.ClientError, TimeoutError, ValueError, AneelError) as err:
                last_error = err
                _LOGGER.debug("Tentativa %s de consultar a ANEEL falhou: %s", attempt + 1, err)
                if attempt < self._attempts - 1:
                    await asyncio.sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)])
        raise AneelError(f"Falha ao consultar a ANEEL: {last_error}") from last_error
