"""Config flow for Bandeira Tarifária ANEEL."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)

from .api import AneelClient, AneelError
from .const import (
    CONF_INTERVAL,
    DEFAULT_INTERVAL,
    DOMAIN,
    MAX_INTERVAL,
    MIN_INTERVAL,
    NAME,
)


def _schema(default: int) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_INTERVAL, default=default): NumberSelector(
                NumberSelectorConfig(
                    min=MIN_INTERVAL,
                    max=MAX_INTERVAL,
                    step=1,
                    mode=NumberSelectorMode.SLIDER,
                    unit_of_measurement="h",
                )
            )
        }
    )


class FlagConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the polling interval and check that ANEEL answers."""
        errors: dict[str, str] = {}
        if user_input is not None:
            client = AneelClient(async_get_clientsession(self.hass), attempts=1)
            try:
                await client.async_get_latest(count=1)
            except AneelError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title=NAME,
                    data={},
                    options={CONF_INTERVAL: int(user_input[CONF_INTERVAL])},
                )

        return self.async_show_form(
            step_id="user", data_schema=_schema(DEFAULT_INTERVAL), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Options: change the polling interval later."""
        return FlagOptionsFlow()


class FlagOptionsFlow(OptionsFlow):
    """Change the polling interval without reinstalling."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the interval slider."""
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_INTERVAL: int(user_input[CONF_INTERVAL])}
            )
        current = int(self.config_entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL))
        return self.async_show_form(step_id="init", data_schema=_schema(current))
