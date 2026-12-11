"""Sensors for the Ginko integration."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import Departure, LineDirection
from .const import ATTRIBUTION, DOMAIN, TIME_TYPE_TEXT
from .coordinator import GinkoConfigEntry, GinkoCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GinkoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors.

    Per stop: for each line/direction, one sensor per departure rank
    (1..nb_departures), plus one traffic sensor.
    """
    coordinator = entry.runtime_data
    _async_remove_stale(hass, entry)
    known: set[tuple[str, str]] = set()

    @callback
    def _add_new_lines() -> None:
        new: list[SensorEntity] = []
        for stop_id in coordinator.stop_ids:
            for key, line in coordinator.stop_lines.get(stop_id, {}).items():
                if (stop_id, key) not in known:
                    known.add((stop_id, key))
                    new.extend(
                        GinkoDepartureSensor(coordinator, stop_id, line, rank)
                        for rank in range(1, coordinator.nb_departures + 1)
                    )
        if new:
            async_add_entities(new)

    async_add_entities(
        GinkoTrafficSensor(coordinator, stop_id) for stop_id in coordinator.stop_ids
    )
    _add_new_lines()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_lines))


_RANK_SUFFIX = re.compile(r"_(?:aller|retour)_(\d+)$")


@callback
def _async_remove_stale(hass: HomeAssistant, entry: GinkoConfigEntry) -> None:
    """Remove entities/devices of stops no longer configured or ranks above N."""
    coordinator = entry.runtime_data
    prefixes = tuple(f"{stop_id}_" for stop_id in coordinator.stop_ids)
    ent_reg = er.async_get(hass)
    for ent in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
        rank = _RANK_SUFFIX.search(ent.unique_id)
        if not ent.unique_id.startswith(prefixes) or (
            rank and int(rank[1]) > coordinator.nb_departures
        ):
            ent_reg.async_remove(ent.entity_id)
    dev_reg = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
        stop_ids = {i for d, i in device.identifiers if d == DOMAIN}
        if not stop_ids.intersection(coordinator.stop_ids):
            dev_reg.async_update_device(
                device.id, remove_config_entry_id=entry.entry_id
            )


class GinkoEntity(CoordinatorEntity[GinkoCoordinator]):
    """Base entity attached to a stop device."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: GinkoCoordinator, stop_id: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._stop_id = stop_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, stop_id)},
            name=coordinator.stop_name(stop_id),
            manufacturer="Ginko",
            model=f"Arrêt {stop_id}",
            entry_type=DeviceEntryType.SERVICE,
        )


class GinkoDepartureSensor(GinkoEntity, SensorEntity):
    """Departure of rank N (1 = next) of one line/direction at a stop."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _unrecorded_attributes = frozenset({"passages", "minutes_restantes"})

    def __init__(
        self,
        coordinator: GinkoCoordinator,
        stop_id: str,
        line: LineDirection,
        rank: int = 1,
    ) -> None:
        """Initialize the sensor.

        Rank 1 keeps the original unique id (and the full ``passages`` list).
        """
        super().__init__(coordinator, stop_id)
        self._line = line
        self._rank = rank
        self._attr_translation_placeholders = {
            "line": line.line_number,
            "destination": line.destination or ("aller" if line.sens_aller else "retour"),
        }
        if rank == 1:
            self._attr_unique_id = f"{stop_id}_{line.key}"
            self._attr_translation_key = "departure"
        else:
            self._attr_unique_id = f"{stop_id}_{line.key}_{rank}"
            self._attr_translation_key = "departure_rank"
            self._attr_translation_placeholders["rank"] = str(rank)
        self._attr_icon = "mdi:tram" if line.tram else "mdi:bus"

    def _departures(self) -> list[Departure]:
        if self.coordinator.data is None:
            return []
        stop = self.coordinator.data.stops.get(self._stop_id)
        return stop.departures.get(self._line.key, []) if stop else []

    def _passages(self) -> list[dict[str, Any]]:
        """Upcoming departures (past ones excluded), at most nb_departures."""
        fetched_at = self.coordinator.data.fetched_at if self.coordinator.data else None
        now = dt_util.utcnow()
        passages: list[dict[str, Any]] = []
        for dep in self._departures():
            expected: datetime | None = None
            minutes: int | None = None
            if dep.time_type != TIME_TYPE_TEXT and fetched_at is not None:
                expected = fetched_at + timedelta(seconds=dep.seconds)
                if expected < now:
                    continue
                minutes = max(0, round((expected - now).total_seconds() / 60))
            passages.append(
                {
                    "heure_estimee": dt_util.as_local(expected).isoformat()
                    if expected
                    else None,
                    "minutes_restantes": minutes,
                    "temps_reel": dep.realtime,
                    "texte": dep.text,
                    "destination": dep.destination,
                }
            )
        return passages[: self.coordinator.nb_departures]

    def _passage(self, passages: list[dict[str, Any]]) -> dict[str, Any] | None:
        """The passage of this sensor's rank, if any."""
        return passages[self._rank - 1] if len(passages) >= self._rank else None

    @property
    def native_value(self) -> datetime | None:
        """Time of the departure of this rank; None (unknown) if none or text only."""
        passage = self._passage(self._passages())
        if passage and passage["heure_estimee"]:
            return dt_util.parse_datetime(passage["heure_estimee"])
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Line, direction, stop, details of this departure (and all, for rank 1)."""
        passages = self._passages()
        passage = self._passage(passages) or {}
        attrs: dict[str, Any] = {
            "ligne": self._line.line_number,
            "ligne_id": self._line.line_id,
            "sens": "aller" if self._line.sens_aller else "retour",
            "direction": self._line.destination,
            "arret": self.coordinator.stop_name(self._stop_id),
            "arret_id": self._stop_id,
            "couleur_fond": self._line.background_color,
            "couleur_texte": self._line.text_color,
            "rang": self._rank,
            "minutes_restantes": passage.get("minutes_restantes"),
            "temps_reel": passage.get("temps_reel"),
            "texte": passage.get("texte"),
            "destination": passage.get("destination"),
        }
        if self._rank == 1:
            attrs["passages"] = passages
        return attrs


class GinkoTrafficSensor(GinkoEntity, SensorEntity):
    """Number of active traffic messages concerning a stop."""

    _attr_translation_key = "traffic"
    _attr_icon = "mdi:alert-circle-outline"
    # Message texts can be long: keep them out of the recorder database.
    _unrecorded_attributes = frozenset({"perturbations"})

    def __init__(self, coordinator: GinkoCoordinator, stop_id: str) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, stop_id)
        self._attr_unique_id = f"{stop_id}_traffic"

    def _messages(self) -> list[Any]:
        if self.coordinator.data is None:
            return []
        stop = self.coordinator.data.stops.get(self._stop_id)
        return stop.messages if stop else []

    @property
    def native_value(self) -> int:
        """Number of messages (0 = nothing to report)."""
        return len(self._messages())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """List of traffic messages."""
        return {
            "arret": self.coordinator.stop_name(self._stop_id),
            "arret_id": self._stop_id,
            "perturbations": [
                {
                    "lignes": [self.coordinator.line_number(x) for x in m.line_ids],
                    "titre": m.title,
                    "message": m.text,
                    "etat": m.state,
                    "url": m.url,
                }
                for m in self._messages()
            ],
        }
