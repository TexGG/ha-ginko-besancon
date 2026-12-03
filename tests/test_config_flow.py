"""Tests for the Ginko config flow."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ginko.config_flow import CONF_NAMES
from custom_components.ginko.const import (
    CONF_NB_DEPARTURES,
    CONF_SCAN_INTERVAL,
    CONF_STOP_NAMES,
    CONF_STOPS,
    DOMAIN,
)

from .conftest import API_KEY, USER_STOPS, GinkoApiMock


def _options(result: dict) -> dict[str, str]:
    """{value: label} of the select field of a form."""
    schema = result["data_schema"].schema
    key = next(k for k in schema if k in (CONF_STOPS, CONF_NAMES))
    options = schema[key].config["options"]
    return {
        (o["value"] if isinstance(o, dict) else o): (
            o["label"] if isinstance(o, dict) else o
        )
        for o in options
    }


async def test_full_flow(hass: HomeAssistant, ginko_api: GinkoApiMock) -> None:
    """Key -> stop names -> quays -> entry, default number of departures (2)."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: f" {API_KEY} "}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "stops"
    names = _options(result)
    assert len(names) == 698  # deduplicated names of the real list
    assert "Gare Viotte" in names

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_NAMES: ["Chemin Français", "Henri Baigue", "Gare Viotte"]},
    )
    assert result["step_id"] == "quays"
    quays = _options(result)
    assert quays["t_gvio1"] == "Gare Viotte — T1 → Gare Viotte (arrivée) (t_gvio1)"
    assert quays["t_gvio2"] == "Gare Viotte — T1 → Hauts du Chazal (t_gvio2)"
    assert quays["HBAIGUE1"] == (
        "Henri Baigue — 8 → Centre-ville - Battant, 12 → Prés de Vaux (HBAIGUE1)"
    )
    schema = result["data_schema"].schema
    nb_key = next(k for k in schema if k == CONF_NB_DEPARTURES)
    assert nb_key.default() == 2

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_STOPS: USER_STOPS, CONF_NB_DEPARTURES: 2}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_API_KEY: API_KEY}
    assert result["options"][CONF_STOPS] == USER_STOPS
    assert result["options"][CONF_STOP_NAMES]["HBAIGUE1"] == "Henri Baigue"
    assert result["options"][CONF_NB_DEPARTURES] == 2
    assert result["options"][CONF_SCAN_INTERVAL] == 60


async def test_invalid_key(hass: HomeAssistant, ginko_api: GinkoApiMock) -> None:
    """An invalid key shows an error and allows retry."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "wrong"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_cannot_connect(hass: HomeAssistant, ginko_api: GinkoApiMock) -> None:
    """A network error shows cannot_connect."""
    ginko_api.exc = TimeoutError()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    assert result["errors"] == {"base": "cannot_connect"}


async def test_invalid_stop(hass: HomeAssistant, ginko_api: GinkoApiMock) -> None:
    """Unknown names, or quays outside the chosen names, are rejected."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    flow = hass.config_entries.flow._progress[result["flow_id"]]  # noqa: SLF001
    result = await flow.async_step_stops({CONF_NAMES: ["Nulle part"]})
    assert result["errors"] == {CONF_NAMES: "invalid_stops"}
    result = await flow.async_step_stops({CONF_NAMES: ["Gare Viotte"]})
    assert result["step_id"] == "quays"
    for bad in (["ZZZZ99"], ["HBAIGUE1"], []):
        result = await flow.async_step_quays({CONF_STOPS: bad, CONF_NB_DEPARTURES: 2})
        assert result["errors"] == {CONF_STOPS: "invalid_stops"}


async def test_reauth_keeps_options(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Reauth replaces only the key."""
    config_entry.add_to_hass(hass)
    result = await config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "wrong"}
    )
    assert result["errors"] == {"base": "invalid_auth"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data[CONF_API_KEY] == API_KEY
    assert config_entry.options[CONF_STOPS] == USER_STOPS


async def test_reconfigure(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Reconfigure replaces the key at any time."""
    config_entry.add_to_hass(hass)
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: API_KEY}
    )
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.options[CONF_STOPS] == USER_STOPS


async def test_options(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Options change stops, number of departures and interval."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    names_key = next(k for k in result["data_schema"].schema if k == CONF_NAMES)
    assert names_key.default() == ["Chemin Français", "Henri Baigue", "Gare Viotte"]
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_NAMES: ["Gare Viotte"], CONF_NB_DEPARTURES: 5, CONF_SCAN_INTERVAL: 120},
    )
    assert result["step_id"] == "quays"
    stops_key = next(k for k in result["data_schema"].schema if k == CONF_STOPS)
    assert stops_key.default() == ["t_gvio1"]  # current quay pre-ticked
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_STOPS: ["t_gvio2"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert config_entry.options[CONF_STOPS] == ["t_gvio2"]
    assert config_entry.options[CONF_STOP_NAMES] == {"t_gvio2": "Gare Viotte"}
    assert config_entry.options[CONF_SCAN_INTERVAL] == 120
    assert config_entry.options[CONF_NB_DEPARTURES] == 5
    assert config_entry.runtime_data.nb_departures == 5  # reloaded


async def test_single_instance(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Only one entry is allowed."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"
