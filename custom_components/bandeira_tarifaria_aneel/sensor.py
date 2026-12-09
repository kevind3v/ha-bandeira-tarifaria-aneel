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

from .const import FLAG_COLORS, FLAG_OPTIONS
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


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FlagConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add sensors."""
    coordinator = entry.runtime_data
    async_add_entities(FlagSensor(coordinator, desc) for desc in SENSORS)


class FlagSensor(FlagEntity, SensorEntity):
    """A tariff flag sensor."""

    entity_description: FlagSensorDescription

    def __init__(self, coordinator, description: FlagSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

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
