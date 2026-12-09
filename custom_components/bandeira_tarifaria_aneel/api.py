"""Client for the ANEEL open data API (tariff flags).

Kept free of Home Assistant imports so it can be tested on its own.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date
import json
import logging
from typing import Any
import unicodedata

import aiohttp

from .const import API_URL, FLAG_KEYS, RESOURCE_ID, TARIFF_RESOURCE_ID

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


# --- Distributor tariffs (TE + TUSD) -------------------------------------
# Residential conventional tariff: subgroup B1, "Tarifa de Aplicação".
TARIFF_FILTERS: dict[str, str] = {
    "DscBaseTarifaria": "Tarifa de Aplicação",
    "DscSubGrupo": "B1",
    "DscModalidadeTarifaria": "Convencional",
    "DscClasse": "Residencial",
    "DscSubClasse": "Residencial",
    "DscDetalhe": "Não se aplica",
    "NomPostoTarifario": "Não se aplica",
    "SigAgenteAcessante": "Não se aplica",
}


@dataclass(frozen=True, slots=True)
class TariffRecord:
    """Distributor base tariff in force (without taxes)."""

    distributor: str
    te_kwh: float
    tusd_kwh: float
    start: date
    end: date | None
    resolution: str | None

    @property
    def base_kwh(self) -> float:
        """TE + TUSD in R$/kWh."""
        return round(self.te_kwh + self.tusd_kwh, 5)

    def as_dict(self) -> dict[str, Any]:
        """Serializable view."""
        return {
            "distribuidora": self.distributor,
            "te_kwh": self.te_kwh,
            "tusd_kwh": self.tusd_kwh,
            "tarifa_base_kwh": self.base_kwh,
            "inicio_vigencia": self.start.isoformat(),
            "fim_vigencia": self.end.isoformat() if self.end else None,
            "resolucao": self.resolution,
        }


def _per_kwh(value: float, unit: str | None) -> float:
    """ANEEL publishes R$/MWh; convert to R$/kWh."""
    if unit and _normalize(unit) == "kwh":
        return round(value, 5)
    return round(value / 1000, 5)


def parse_tariffs(payload: Any, today: date) -> TariffRecord:
    """Pick the residential B1 tariff in force on `today`."""
    if not isinstance(payload, dict) or not payload.get("success"):
        raise AneelError("A API de tarifas da ANEEL respondeu sem sucesso")
    raw_records = (payload.get("result") or {}).get("records") or []
    candidates: list[TariffRecord] = []
    for raw in raw_records:
        try:
            if any(
                _normalize(str(raw.get(field) or "")) != _normalize(value)
                for field, value in TARIFF_FILTERS.items()
            ):
                continue
            start = _parse_date(raw.get("DatInicioVigencia"))
            end = _parse_date(raw.get("DatFimVigencia"))
            if start is None or start > today or (end is not None and end < today):
                continue
            unit = raw.get("DscUnidadeTerciaria")
            candidates.append(
                TariffRecord(
                    distributor=str(raw.get("SigAgente") or "").strip(),
                    te_kwh=_per_kwh(parse_decimal(raw.get("VlrTE")), unit),
                    tusd_kwh=_per_kwh(parse_decimal(raw.get("VlrTUSD")), unit),
                    start=start,
                    end=end,
                    resolution=(raw.get("DscREH") or None),
                )
            )
        except (TypeError, ValueError) as err:
            _LOGGER.debug("Registro de tarifa ignorado (%s): %s", err, raw)
    if not candidates:
        raise AneelError("Nenhuma tarifa residencial B1 vigente encontrada para a distribuidora")
    return max(candidates, key=lambda r: r.start)


def final_price(base_with_flag: float, icms_pct: float, pis_cofins_pct: float) -> float:
    """Price with taxes, as on the bill.

    ICMS is charged "por dentro" and PIS/COFINS is calculated on the value
    without ICMS (STF, RE 574.706), so: value / ((1 - ICMS) * (1 - PIS/COFINS)).
    """
    icms, pis_cofins = icms_pct / 100, pis_cofins_pct / 100
    if not (0 <= icms < 1 and 0 <= pis_cofins < 1):
        raise ValueError("Alíquota de imposto inválida")
    return round(base_with_flag / ((1 - icms) * (1 - pis_cofins)), 5)


class AneelClient:
    """Fetches tariff flags and distributor tariffs."""

    def __init__(self, session: aiohttp.ClientSession, *, attempts: int = 3) -> None:
        self._session = session
        self._attempts = max(1, attempts)

    async def _async_search(self, params: dict[str, str]) -> Any:
        last_error: Exception | None = None
        for attempt in range(self._attempts):
            try:
                async with self._session.get(
                    API_URL,
                    params=params,
                    timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
                ) as resp:
                    resp.raise_for_status()
                    return await resp.json(content_type=None)
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                last_error = err
                _LOGGER.debug("Tentativa %s de consultar a ANEEL falhou: %s", attempt + 1, err)
                if attempt < self._attempts - 1:
                    await asyncio.sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)])
        raise AneelError(f"Falha ao consultar a ANEEL: {last_error}") from last_error

    async def async_get_latest(self, count: int = 3) -> list[FlagRecord]:
        """Return the most recent `count` months of flags, newest first."""
        payload = await self._async_search(
            {"resource_id": RESOURCE_ID, "limit": str(count), "sort": "DatCompetencia desc"}
        )
        return parse_response(payload)

    async def async_get_distributors(self) -> list[str]:
        """Distributor names (SigAgente) available in the tariff table."""
        payload = await self._async_search(
            {
                "resource_id": TARIFF_RESOURCE_ID,
                "fields": "SigAgente",
                "distinct": "true",
                "limit": "1000",
                "sort": "SigAgente",
            }
        )
        if not isinstance(payload, dict) or not payload.get("success"):
            raise AneelError("A API de tarifas da ANEEL respondeu sem sucesso")
        names = {
            str(r.get("SigAgente") or "").strip()
            for r in (payload.get("result") or {}).get("records") or []
        }
        names.discard("")
        if not names:
            raise AneelError("A ANEEL não retornou nenhuma distribuidora")
        return sorted(names, key=_normalize)

    async def async_get_tariff(self, distributor: str, today: date) -> TariffRecord:
        """Residential B1 tariff in force for the distributor."""
        filters = {"SigAgente": distributor, "DscSubGrupo": "B1"}
        payload = await self._async_search(
            {
                "resource_id": TARIFF_RESOURCE_ID,
                "filters": json.dumps(filters, ensure_ascii=False),
                "limit": "200",
                "sort": "DatInicioVigencia desc",
            }
        )
        return parse_tariffs(payload, today)
