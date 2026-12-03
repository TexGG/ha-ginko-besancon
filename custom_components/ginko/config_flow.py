"""Config flow for the Ginko integration.

Stops are chosen in two steps: first the stop names (deduplicated list from
/DR/getArrets.do), then the physical stops (quays) carrying those names, each
labelled with the lines and directions it serves, because one name usually
covers one quay per direction and per mode.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from typing import Any

import probatio
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    GinkoApiClient,
    GinkoAuthError,
    GinkoConnectionError,
    GinkoError,
    LineDirection,
    Stop,
)
from .const import (
    BASE_URL,
    CONF_NB_DEPARTURES,
    CONF_SCAN_INTERVAL,
    CONF_STOP_NAMES,
    CONF_STOPS,
    DEFAULT_NB_DEPARTURES,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_NB_DEPARTURES,
    MAX_SCAN_INTERVAL,
    MIN_NB_DEPARTURES,
    MIN_SCAN_INTERVAL,
)
from .coordinator import GinkoConfigEntry

_LOGGER = logging.getLogger(__name__)

CONF_NAMES = "names"

API_KEY_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_API_KEY): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        )
    }
)


async def _async_fetch_stops(
    hass: HomeAssistant, api_key: str
) -> tuple[list[Stop], str | None]:
    """Validate the key by loading the stop list. Return (stops, error)."""
    client = GinkoApiClient(async_get_clientsession(hass), api_key)
    try:
        return await client.async_get_stops(), None
    except GinkoAuthError:
        return [], "invalid_auth"
    except GinkoConnectionError:
        return [], "cannot_connect"
    except GinkoError:
        _LOGGER.exception("Unexpected API error")
        return [], "unknown"


def quay_label(stop: Stop, lines: list[LineDirection] | None) -> str:
    """Label of a quay: name, lines/directions served, id.

    A direction whose destination is the stop itself means the quay is only
    the arrival platform of a terminus: it is flagged as such.
    """
    if lines is None:
        detail = "?"
    elif not lines:
        detail = "aucune ligne aujourd'hui"
    else:
        parts = []
        for line in lines:
            part = f"{line.line_number} → {line.destination}"
            if stop.name.casefold() in (d.casefold() for d in line.destinations):
                part += " (arrivée)"
            parts.append(part)
        detail = ", ".join(parts)
    return f"{stop.name} — {detail} ({stop.id})"


async def _async_quay_options(
    hass: HomeAssistant, api_key: str, stops: list[Stop], names: list[str]
) -> list[SelectOptionDict]:
    """Options for the physical stops carrying the selected names."""
    client = GinkoApiClient(async_get_clientsession(hass), api_key)
    wanted = set(names)
    quays = [s for s in stops if s.name in wanted]
    results = await asyncio.gather(
        *(client.async_get_stop_lines(q.id) for q in quays), return_exceptions=True
    )
    return [
        SelectOptionDict(
            value=quay.id,
            label=quay_label(quay, None if isinstance(lines, BaseException) else lines),
        )
        for quay, lines in zip(quays, results, strict=True)
    ]


def _names_selector(stops: list[Stop]) -> SelectSelector:
    """Searchable multi-select of the distinct stop names."""
    names = list(dict.fromkeys(s.name for s in stops))
    return SelectSelector(
        SelectSelectorConfig(
            options=names, multiple=True, mode=SelectSelectorMode.DROPDOWN, sort=False
        )
    )


def _quays_selector(options: list[SelectOptionDict]) -> SelectSelector:
    """Multi-select of quays, shown as a checkbox list."""
    return SelectSelector(
        SelectSelectorConfig(
            options=options, multiple=True, mode=SelectSelectorMode.LIST, sort=False
        )
    )


def _nb_selector() -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=MIN_NB_DEPARTURES,
            max=MAX_NB_DEPARTURES,
            step=1,
            mode=NumberSelectorMode.BOX,
        )
    )


def _interval_selector() -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=MIN_SCAN_INTERVAL,
            max=MAX_SCAN_INTERVAL,
            step=1,
            mode=NumberSelectorMode.BOX,
            unit_of_measurement="s",
        )
    )


def _valid_names(selected: list[str], stops: list[Stop]) -> bool:
    known = {s.name for s in stops}
    return bool(selected) and all(name in known for name in selected)


def _validate_stops(
    selected: list[str], stops: list[Stop], allowed: set[str]
) -> dict[str, str] | None:
    """Return the {id: name} mapping, or None if a selected id is not valid."""
    names = {s.id: s.name for s in stops}
    if not selected or any(i not in names or i not in allowed for i in selected):
        return None
    return {stop_id: names[stop_id] for stop_id in selected}


class GinkoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Ginko."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._api_key: str = ""
        self._stops: list[Stop] = []
        self._quay_options: list[SelectOptionDict] = []

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: GinkoConfigEntry) -> GinkoOptionsFlow:
        """Return the options flow."""
        return GinkoOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 1: API key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            stops, error = await _async_fetch_stops(self.hass, api_key)
            if error:
                errors["base"] = error
            else:
                self._api_key, self._stops = api_key, stops
                return await self.async_step_stops()
        return self.async_show_form(
            step_id="user",
            data_schema=API_KEY_SCHEMA,
            errors=errors,
            description_placeholders={"api_url": f"{BASE_URL}/"},
        )

    async def async_step_stops(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 2: stop names."""
        errors: dict[str, str] = {}
        if user_input is not None:
            names = user_input.get(CONF_NAMES, [])
            if _valid_names(names, self._stops):
                self._quay_options = await _async_quay_options(
                    self.hass, self._api_key, self._stops, names
                )
                return await self.async_step_quays()
            errors[CONF_NAMES] = "invalid_stops"
        schema = probatio.Schema(
            {probatio.Required(CONF_NAMES): _names_selector(self._stops)}
        )
        return self.async_show_form(step_id="stops", data_schema=schema, errors=errors)

    async def async_step_quays(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 3: quays (direction) and number of departures."""
        errors: dict[str, str] = {}
        allowed = {o["value"] for o in self._quay_options}
        if user_input is not None:
            names = _validate_stops(user_input.get(CONF_STOPS, []), self._stops, allowed)
            if names is None:
                errors[CONF_STOPS] = "invalid_stops"
            else:
                return self.async_create_entry(
                    title="Ginko",
                    data={CONF_API_KEY: self._api_key},
                    options={
                        CONF_STOPS: list(names),
                        CONF_STOP_NAMES: names,
                        CONF_NB_DEPARTURES: int(user_input[CONF_NB_DEPARTURES]),
                        CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                    },
                )
        schema = probatio.Schema(
            {
                probatio.Required(CONF_STOPS): _quays_selector(self._quay_options),
                probatio.Required(
                    CONF_NB_DEPARTURES, default=DEFAULT_NB_DEPARTURES
                ): _nb_selector(),
            }
        )
        return self.async_show_form(step_id="quays", data_schema=schema, errors=errors)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start reauth when the key is invalid or expired."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new API key (stops and entities are kept)."""
        return await self._async_step_new_key(
            "reauth_confirm", self._get_reauth_entry(), user_input
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Replace the API key at any time (e.g. daily temporary key)."""
        return await self._async_step_new_key(
            "reconfigure", self._get_reconfigure_entry(), user_input
        )

    async def _async_step_new_key(
        self,
        step_id: str,
        entry: GinkoConfigEntry,
        user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            _, error = await _async_fetch_stops(self.hass, api_key)
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_KEY: api_key}
                )
        return self.async_show_form(
            step_id=step_id, data_schema=API_KEY_SCHEMA, errors=errors
        )


class GinkoOptionsFlow(OptionsFlow):
    """Options: stops (name then quay), number of departures, refresh interval."""

    def __init__(self) -> None:
        """Initialize the options flow."""
        self._stops: list[Stop] = []
        self._quay_options: list[SelectOptionDict] = []
        self._settings: dict[str, int] = {}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 1: stop names, number of departures, interval."""
        api_key = self.config_entry.data[CONF_API_KEY]
        if not self._stops:
            self._stops, error = await _async_fetch_stops(self.hass, api_key)
            if error:
                return self.async_abort(reason=error)

        errors: dict[str, str] = {}
        options = self.config_entry.options
        if user_input is not None:
            names = user_input.get(CONF_NAMES, [])
            if _valid_names(names, self._stops):
                self._settings = {
                    CONF_NB_DEPARTURES: int(user_input[CONF_NB_DEPARTURES]),
                    CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                }
                self._quay_options = await _async_quay_options(
                    self.hass, api_key, self._stops, names
                )
                return await self.async_step_quays()
            errors[CONF_NAMES] = "invalid_stops"

        known_names = {s.name for s in self._stops}
        current_names = [
            n
            for n in dict.fromkeys(options.get(CONF_STOP_NAMES, {}).values())
            if n in known_names
        ]
        schema = probatio.Schema(
            {
                probatio.Required(CONF_NAMES, default=current_names): _names_selector(
                    self._stops
                ),
                probatio.Required(
                    CONF_NB_DEPARTURES,
                    default=options.get(CONF_NB_DEPARTURES, DEFAULT_NB_DEPARTURES),
                ): _nb_selector(),
                probatio.Required(
                    CONF_SCAN_INTERVAL,
                    default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): _interval_selector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)

    async def async_step_quays(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 2: quays."""
        errors: dict[str, str] = {}
        allowed = {o["value"] for o in self._quay_options}
        if user_input is not None:
            names = _validate_stops(user_input.get(CONF_STOPS, []), self._stops, allowed)
            if names is None:
                errors[CONF_STOPS] = "invalid_stops"
            else:
                return self.async_create_entry(
                    data={CONF_STOPS: list(names), CONF_STOP_NAMES: names, **self._settings}
                )
        current = [s for s in self.config_entry.options.get(CONF_STOPS, []) if s in allowed]
        schema = probatio.Schema(
            {
                probatio.Required(CONF_STOPS, default=current): _quays_selector(
                    self._quay_options
                )
            }
        )
        return self.async_show_form(step_id="quays", data_schema=schema, errors=errors)
