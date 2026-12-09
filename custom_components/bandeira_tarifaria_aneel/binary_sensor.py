"""Binary sensor: did the last ANEEL query succeed?"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import FlagConfigEntry
from .entity import FlagEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FlagConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the query status sensor."""
    async_add_entities([FlagQueryStatus(entry.runtime_data, "consulta")])


class FlagQueryStatus(FlagEntity, BinarySensorEntity):
    """On when the last query to ANEEL succeeded."""

    _attr_translation_key = "consulta"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        """Always available: it reports the failure itself."""
        return True

    @property
    def is_on(self) -> bool:
        """Last query OK."""
        return self.coordinator.last_update_success

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """When it last worked and the last error."""
        last = self.coordinator.last_success
        return {
            "ultima_consulta_ok": last.isoformat() if last else None,
            "ultimo_erro": self.coordinator.last_error,
            "erro_tarifa": self.coordinator.tariff_error,
        }
