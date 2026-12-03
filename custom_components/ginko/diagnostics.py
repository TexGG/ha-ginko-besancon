"""Diagnostics for the Ginko integration (API key redacted)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant

from .coordinator import GinkoConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: GinkoConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    data = coordinator.data
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), {CONF_API_KEY}),
            "options": dict(entry.options),
        },
        "stop_lines": {
            stop_id: {key: asdict(line) for key, line in lines.items()}
            for stop_id, lines in coordinator.stop_lines.items()
        },
        "data": asdict(data) if data else None,
    }
