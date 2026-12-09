"""Button to query ANEEL right now."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import FlagConfigEntry
from .entity import FlagEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FlagConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the refresh button."""
    async_add_entities([FlagRefreshButton(entry.runtime_data, "atualizar")])


class FlagRefreshButton(FlagEntity, ButtonEntity):
    """Force a query to ANEEL."""

    _attr_translation_key = "atualizar"

    @property
    def available(self) -> bool:
        """Usable even when the data is stale."""
        return True

    async def async_press(self) -> None:
        """Query now."""
        await self.coordinator.async_refresh()
