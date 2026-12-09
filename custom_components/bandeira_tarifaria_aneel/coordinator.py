"""Data update coordinator for Bandeira Tarifária ANEEL."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import AneelClient, AneelError, FlagRecord
from .const import CONF_INTERVAL, DEFAULT_INTERVAL, DOMAIN, EVENT_FLAG_CHANGED

_LOGGER = logging.getLogger(__name__)

type FlagConfigEntry = ConfigEntry[FlagCoordinator]


@dataclass(frozen=True, slots=True)
class FlagData:
    """Current and previous month."""

    current: FlagRecord
    previous: FlagRecord | None


class FlagCoordinator(DataUpdateCoordinator[FlagData]):
    """Polls ANEEL on the interval chosen by the user."""

    config_entry: FlagConfigEntry

    def __init__(self, hass: HomeAssistant, entry: FlagConfigEntry) -> None:
        hours = int(entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL))
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(hours=hours),
        )
        self.client = AneelClient(async_get_clientsession(hass))
        self.last_success: datetime | None = None
        self.last_error: str | None = None

    async def _async_update_data(self) -> FlagData:
        try:
            records = await self.client.async_get_latest()
        except AneelError as err:
            self.last_error = str(err)
            raise UpdateFailed(str(err)) from err

        new = FlagData(current=records[0], previous=records[1] if len(records) > 1 else None)
        self._fire_change_event(self.data, new)
        self.last_success = dt_util.utcnow()
        self.last_error = None
        return new

    def _fire_change_event(self, old: FlagData | None, new: FlagData) -> None:
        """Fire an event when a new month is published with a different flag."""
        if old is None:
            return
        if new.current.competence <= old.current.competence:
            return
        if new.current.name == old.current.name:
            return
        self.hass.bus.async_fire(
            EVENT_FLAG_CHANGED,
            {
                **new.current.as_dict(),
                "bandeira_anterior": old.current.key,
                "competencia_anterior": old.current.competence_str,
            },
        )
