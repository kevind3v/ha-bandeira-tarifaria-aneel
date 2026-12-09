"""Config flow for Bandeira Tarifária ANEEL.

Steps: user/init (interval + distributor) -> impostos (ICMS mode + PIS/COFINS)
-> icms (only when the user chose to inform the ICMS rate).
"""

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
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import AneelClient, AneelError
from .const import (
    CONF_DISTRIBUTOR,
    CONF_ICMS,
    CONF_ICMS_MODE,
    CONF_INTERVAL,
    CONF_PIS_COFINS,
    DEFAULT_INTERVAL,
    DOMAIN,
    ICMS_MODE_INFORM,
    ICMS_MODE_NONE,
    MAX_INTERVAL,
    MIN_INTERVAL,
    NAME,
    NO_DISTRIBUTOR,
)

TAX_KEYS = (CONF_ICMS_MODE, CONF_ICMS, CONF_PIS_COFINS)


def _percent(maximum: float) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=0, max=maximum, step=0.01, mode=NumberSelectorMode.BOX, unit_of_measurement="%"
        )
    )


def _required(key: str, current: Any) -> vol.Required:
    """Required field, pre-filled only when there is a saved value."""
    return vol.Required(key) if current is None else vol.Required(key, default=current)


class _FlowSteps:
    """Steps shared by the config flow and the options flow."""

    hass: Any
    _options: dict[str, Any]
    _distributors: list[str] | None = None

    async def _async_main_form(
        self, step_id: str, errors: dict[str, str] | None = None
    ) -> ConfigFlowResult:
        errors = dict(errors or {})
        if self._distributors is None:
            try:
                client = AneelClient(async_get_clientsession(self.hass), attempts=1)
                self._distributors = await client.async_get_distributors()
            except AneelError:
                self._distributors = []
                errors.setdefault("base", "distributors_unavailable")
        current = self._options.get(CONF_DISTRIBUTOR, NO_DISTRIBUTOR)
        options = [SelectOptionDict(value=NO_DISTRIBUTOR, label="Nenhuma — só a bandeira")]
        names = list(self._distributors)
        if current != NO_DISTRIBUTOR and current not in names:
            names.insert(0, current)
        options += [SelectOptionDict(value=n, label=n) for n in names]
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_INTERVAL,
                    default=int(self._options.get(CONF_INTERVAL, DEFAULT_INTERVAL)),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_INTERVAL,
                        max=MAX_INTERVAL,
                        step=1,
                        mode=NumberSelectorMode.SLIDER,
                        unit_of_measurement="h",
                    )
                ),
                vol.Required(CONF_DISTRIBUTOR, default=current): SelectSelector(
                    SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
                ),
            }
        )
        return self.async_show_form(step_id=step_id, data_schema=schema, errors=errors)  # type: ignore[attr-defined]

    async def _async_after_main(self, user_input: dict[str, Any]) -> ConfigFlowResult:
        self._options[CONF_INTERVAL] = int(user_input[CONF_INTERVAL])
        self._options[CONF_DISTRIBUTOR] = user_input[CONF_DISTRIBUTOR]
        if user_input[CONF_DISTRIBUTOR] == NO_DISTRIBUTOR:
            for key in TAX_KEYS:
                self._options.pop(key, None)
            return self._async_finish()
        return await self.async_step_impostos()

    async def async_step_impostos(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """ICMS mode and PIS/COFINS, both informed by the user."""
        if user_input is not None:
            self._options[CONF_ICMS_MODE] = user_input[CONF_ICMS_MODE]
            self._options[CONF_PIS_COFINS] = float(user_input[CONF_PIS_COFINS])
            if user_input[CONF_ICMS_MODE] == ICMS_MODE_INFORM:
                return await self.async_step_icms()
            self._options.pop(CONF_ICMS, None)
            return self._async_finish()

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_ICMS_MODE,
                    default=self._options.get(CONF_ICMS_MODE, ICMS_MODE_INFORM),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[ICMS_MODE_INFORM, ICMS_MODE_NONE],
                        translation_key=CONF_ICMS_MODE,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                _required(CONF_PIS_COFINS, self._options.get(CONF_PIS_COFINS)): _percent(30),
            }
        )
        return self.async_show_form(step_id="impostos", data_schema=schema)  # type: ignore[attr-defined]

    async def async_step_icms(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """ICMS rate informed by the user."""
        errors: dict[str, str] = {}
        if user_input is not None:
            icms = float(user_input[CONF_ICMS])
            if icms >= 100:
                errors["base"] = "taxes_too_high"
            else:
                self._options[CONF_ICMS] = icms
                return self._async_finish()

        schema = vol.Schema(
            {
                _required(CONF_ICMS, self._options.get(CONF_ICMS)): _percent(50)
            }
        )
        return self.async_show_form(step_id="icms", data_schema=schema, errors=errors)  # type: ignore[attr-defined]

    def _async_finish(self) -> ConfigFlowResult:
        raise NotImplementedError


class FlagConfigFlow(_FlowSteps, ConfigFlow, domain=DOMAIN):
    """Initial setup."""

    VERSION = 1

    def __init__(self) -> None:
        self._options: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Interval and distributor; checks that ANEEL answers."""
        if user_input is None:
            return await self._async_main_form("user")
        try:
            await AneelClient(async_get_clientsession(self.hass), attempts=1).async_get_latest(
                count=1
            )
        except AneelError:
            return await self._async_main_form("user", {"base": "cannot_connect"})
        return await self._async_after_main(user_input)

    def _async_finish(self) -> ConfigFlowResult:
        return self.async_create_entry(title=NAME, data={}, options=self._options)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Change everything later in Configure."""
        return FlagOptionsFlow()


class FlagOptionsFlow(_FlowSteps, OptionsFlow):
    """Change interval, distributor and taxes without reinstalling."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """First options step."""
        if not hasattr(self, "_options"):
            self._options = dict(self.config_entry.options)
        if user_input is None:
            return await self._async_main_form("init")
        return await self._async_after_main(user_input)

    def _async_finish(self) -> ConfigFlowResult:
        return self.async_create_entry(data=self._options)
