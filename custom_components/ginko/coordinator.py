"""Data update coordinator for the Ginko integration."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    Departure,
    GinkoApiClient,
    GinkoApiError,
    GinkoAuthError,
    GinkoConnectionError,
    LineDirection,
    TrafficMessage,
)
from .const import (
    CONF_NB_DEPARTURES,
    CONF_SCAN_INTERVAL,
    CONF_STOP_NAMES,
    CONF_STOPS,
    DEFAULT_NB_DEPARTURES,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

type GinkoConfigEntry = ConfigEntry[GinkoCoordinator]


@dataclass(slots=True)
class StopData:
    """Data for one stop, refreshed each cycle."""

    departures: dict[str, list[Departure]] = field(default_factory=dict)
    messages: list[TrafficMessage] = field(default_factory=list)


@dataclass(slots=True)
class GinkoData:
    """Data returned by the coordinator."""

    fetched_at: datetime
    stops: dict[str, StopData]


class GinkoCoordinator(DataUpdateCoordinator[GinkoData]):
    """Fetch departures and traffic messages for all configured stops."""

    config_entry: GinkoConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: GinkoConfigEntry, client: GinkoApiClient
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.client = client
        self.options_snapshot: dict = dict(entry.options)
        self.stop_ids: list[str] = list(entry.options.get(CONF_STOPS, []))
        self.stop_names: dict[str, str] = dict(entry.options.get(CONF_STOP_NAMES, {}))
        self.nb_departures: int = int(
            entry.options.get(CONF_NB_DEPARTURES, DEFAULT_NB_DEPARTURES)
        )
        # Lines/directions known for each stop; may grow when new ones appear.
        self.stop_lines: dict[str, dict[str, LineDirection]] = {}

    def stop_name(self, stop_id: str) -> str:
        """Return the display name of a stop."""
        return self.stop_names.get(stop_id, stop_id)

    def line_number(self, line_id: str) -> str:
        """Return the public number of a line known at any stop."""
        for lines in self.stop_lines.values():
            for line in lines.values():
                if line.line_id == line_id:
                    return line.line_number
        return line_id

    async def _async_setup(self) -> None:
        """Load the lines serving each stop (once, at setup)."""
        try:
            results = await asyncio.gather(
                *(self.client.async_get_stop_lines(s) for s in self.stop_ids)
            )
        except GinkoAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except (GinkoConnectionError, GinkoApiError) as err:
            raise UpdateFailed(str(err)) from err
        for stop_id, lines in zip(self.stop_ids, results, strict=True):
            self.stop_lines[stop_id] = {line.key: line for line in lines}

    async def _async_update_data(self) -> GinkoData:
        """Fetch one cycle: one call per stop plus one traffic call."""
        try:
            all_departures, messages = await asyncio.gather(
                asyncio.gather(*(self._async_fetch_departures(s) for s in self.stop_ids)),
                self.client.async_get_messages(self.stop_ids),
            )
        except GinkoAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except (GinkoConnectionError, GinkoApiError) as err:
            raise UpdateFailed(str(err)) from err

        now = dt_util.utcnow()
        stops: dict[str, StopData] = {}
        for stop_id, departures in zip(self.stop_ids, all_departures, strict=True):
            stop = StopData()
            for dep in departures:
                self._register_line(stop_id, dep)
                stop.departures.setdefault(dep.key, []).append(dep)
            for deps in stop.departures.values():
                deps.sort(key=lambda d: d.seconds)
            stop.messages = [m for m in messages if self._concerns(stop_id, m)]
            stops[stop_id] = stop
        return GinkoData(fetched_at=now, stops=stops)

    async def _async_fetch_departures(self, stop_id: str) -> list[Departure]:
        """Fetch departures of one stop; an unknown stop does not break the others."""
        try:
            return await self.client.async_get_departures(stop_id, self.nb_departures)
        except GinkoApiError as err:
            _LOGGER.warning("No departures for stop %s: %s", stop_id, err)
            return []

    def _register_line(self, stop_id: str, dep: Departure) -> None:
        """Add a line/direction not returned at setup (dynamic discovery)."""
        lines = self.stop_lines.setdefault(stop_id, {})
        if dep.key not in lines:
            lines[dep.key] = LineDirection(
                line_id=dep.line_id,
                line_number=dep.line_number,
                sens_aller=dep.sens_aller,
                destinations=[dep.destination] if dep.destination else [],
                background_color=dep.background_color,
                text_color=dep.text_color,
                tram=dep.tram,
            )

    def _concerns(self, stop_id: str, message: TrafficMessage) -> bool:
        """Whether a traffic message applies to a stop."""
        if message.stop_ids:
            return stop_id in message.stop_ids
        stop_line_ids = {line.line_id for line in self.stop_lines.get(stop_id, {}).values()}
        return bool(stop_line_ids.intersection(message.line_ids))
