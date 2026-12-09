"""Sensors for Bandeira Tarifária ANEEL."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import final_price
from .const import (
    CONF_ICMS,
    CONF_ICMS_MODE,
    CONF_PIS_COFINS,
    FLAG_COLORS,
    FLAG_OPTIONS,
    ICMS_MODE_INFORM,
)
from .coordinator import FlagConfigEntry, FlagData
from .entity import FlagEntity


def _flag_attributes(data: FlagData) -> dict[str, Any]:
    current, previous = data.current, data.previous
    return {
        "bandeira_nome": current.name,
        "competencia": current.competence_str,
        "adicional_kwh": current.surcharge_kwh,
        "cor": FLAG_COLORS.get(current.key or ""),
        "bandeira_anterior": previous.key if previous else None,
        "competencia_anterior": previous.competence_str if previous else None,
        "atualizado_aneel": current.published.isoformat() if current.published else None,
    }


@dataclass(frozen=True, kw_only=True)
class FlagSensorDescription(SensorEntityDescription):
    """Sensor description with value getters."""

    value_fn: Callable[[FlagData], Any]
    attrs_fn: Callable[[FlagData], dict[str, Any]] | None = None


SENSORS: tuple[FlagSensorDescription, ...] = (
    FlagSensorDescription(
        key="bandeira",
        translation_key="bandeira",
        name=None,  # main entity: uses the device name
        device_class=SensorDeviceClass.ENUM,
        options=FLAG_OPTIONS,
        value_fn=lambda d: d.current.key,
        attrs_fn=_flag_attributes,
    ),
    FlagSensorDescription(
        key="competencia",
        translation_key="competencia",
        value_fn=lambda d: d.current.competence_str,
    ),
    FlagSensorDescription(
        key="adicional",
        translation_key="adicional",
        native_unit_of_measurement="BRL/kWh",
        suggested_display_precision=5,
        value_fn=lambda d: d.current.surcharge_kwh,
    ),
)


def _taxes(entry: FlagConfigEntry) -> tuple[float, float]:
    """(ICMS %, PIS/COFINS %) informed by the user."""
    opts = entry.options
    icms = float(opts.get(CONF_ICMS, 0)) if opts.get(CONF_ICMS_MODE) == ICMS_MODE_INFORM else 0.0
    return icms, float(opts.get(CONF_PIS_COFINS, 0))


def _with_flag(d: FlagData) -> float | None:
    if d.tariff is None:
        return None
    return round(d.tariff.base_kwh + d.current.surcharge_kwh, 5)


def _tariff_attrs(d: FlagData) -> dict[str, Any]:
    return d.tariff.as_dict() if d.tariff else {}


def tariff_sensors(entry: FlagConfigEntry) -> tuple[FlagSensorDescription, ...]:
    """Tariff sensors (only when a distributor is configured)."""
    icms, pis_cofins = _taxes(entry)
    icms_mode = entry.options.get(CONF_ICMS_MODE)

    def final(d: FlagData) -> float | None:
        value = _with_flag(d)
        return None if value is None else final_price(value, icms, pis_cofins)

    def final_attrs(d: FlagData) -> dict[str, Any]:
        return {
            **_tariff_attrs(d),
            "bandeira": d.current.key,
            "adicional_kwh": d.current.surcharge_kwh,
            "tarifa_com_bandeira_kwh": _with_flag(d),
            "icms": icms,
            "icms_modo": icms_mode,
            "pis_cofins": pis_cofins,
            "formula": "(TE + TUSD + adicional) ÷ ((1 − ICMS) × (1 − PIS/COFINS))",
        }

    common = {
        "native_unit_of_measurement": "BRL/kWh",
        "suggested_display_precision": 5,
    }
    return (
        FlagSensorDescription(
            key="tarifa_base",
            translation_key="tarifa_base",
            value_fn=lambda d: d.tariff.base_kwh if d.tariff else None,
            attrs_fn=_tariff_attrs,
            **common,
        ),
        FlagSensorDescription(
            key="tarifa_com_bandeira",
            translation_key="tarifa_com_bandeira",
            value_fn=_with_flag,
            **common,
        ),
        FlagSensorDescription(
            key="tarifa_final",
            translation_key="tarifa_final",
            value_fn=final,
            attrs_fn=final_attrs,
            **common,
        ),
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FlagConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add sensors."""
    coordinator = entry.runtime_data
    descriptions = list(SENSORS)
    if coordinator.distributor is not None:
        descriptions += tariff_sensors(entry)
    async_add_entities(FlagSensor(coordinator, desc) for desc in descriptions)


class FlagSensor(FlagEntity, SensorEntity):
    """A tariff flag sensor."""

    entity_description: FlagSensorDescription

    def __init__(self, coordinator, description: FlagSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        """Tariff sensors also need a tariff to have been fetched."""
        if not super().available:
            return False
        if not self.entity_description.key.startswith("tarifa"):
            return True
        return self.entity_description.value_fn(self.coordinator.data) is not None

    @property
    def native_value(self) -> Any:
        """Current value."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Extra attributes (main sensor only)."""
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)
