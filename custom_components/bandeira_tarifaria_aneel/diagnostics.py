"""Diagnostics for Bandeira Tarifária ANEEL."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import FlagConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FlagConfigEntry
) -> dict[str, Any]:
    """Return diagnostics (no personal data involved)."""
    coordinator = entry.runtime_data
    data = coordinator.data
    return {
        "options": dict(entry.options),
        "update_interval": str(coordinator.update_interval),
        "last_update_success": coordinator.last_update_success,
        "last_success": coordinator.last_success.isoformat() if coordinator.last_success else None,
        "last_error": coordinator.last_error,
        "current": data.current.as_dict() if data else None,
        "previous": data.previous.as_dict() if data and data.previous else None,
        "tariff": data.tariff.as_dict() if data and data.tariff else None,
        "tariff_error": coordinator.tariff_error,
    }
