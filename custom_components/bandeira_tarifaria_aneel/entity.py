"""Base entity for Bandeira Tarifária ANEEL."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import ATTRIBUTION, DATASET_URL, DOMAIN, NAME, STALE_AFTER
from .coordinator import FlagCoordinator


class FlagEntity(CoordinatorEntity[FlagCoordinator]):
    """Common device info and stale-data handling."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: FlagCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name=NAME,
            manufacturer="Dados abertos da ANEEL",
            model="Bandeiras tarifárias",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=DATASET_URL,
        )

    @property
    def available(self) -> bool:
        """Keep the last value while ANEEL is briefly down."""
        coordinator = self.coordinator
        if coordinator.data is None or coordinator.last_success is None:
            return False
        return dt_util.utcnow() - coordinator.last_success < STALE_AFTER
