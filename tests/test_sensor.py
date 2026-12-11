"""Tests for the coordinator and sensors."""

from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ginko.api import html_to_text
from custom_components.ginko.const import (
    ATTRIBUTION,
    CONF_NB_DEPARTURES,
    CONF_STOP_NAMES,
    CONF_STOPS,
    DOMAIN,
)

from .conftest import GinkoApiMock, load_fixture

T1 = "sensor.gare_viotte_t1_gare_viotte"
L8_CENTRE = "sensor.henri_baigue_8_centre_ville_battant"
L12 = "sensor.henri_baigue_12_pres_de_vaux"
L8_VALENTIN = "sensor.chemin_francais_8_espace_valentin"
TRAFFIC_HB = "sensor.henri_baigue_infos_trafic"


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.fixture(autouse=True)
def french(hass: HomeAssistant) -> None:
    """Entity names in French, as for the user."""
    hass.config.language = "fr"


async def test_departure_sensors(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """One sensor per line/direction; state = next departure; sorted passages."""
    before = dt_util.utcnow()
    await _setup(hass, config_entry)

    for entity_id in (T1, L8_CENTRE, L12, L8_VALENTIN):
        assert hass.states.get(entity_id) is not None, entity_id

    state = hass.states.get(L12)
    attrs = state.attributes
    assert attrs["ligne"] == "12"
    assert attrs["direction"] == "Prés de Vaux"  # spelled so by the API
    assert attrs["arret"] == "Henri Baigue"
    assert attrs["arret_id"] == "HBAIGUE1"
    assert attrs["attribution"] == ATTRIBUTION
    passages = attrs["passages"]
    assert len(passages) == 2
    # Fixture: 1340 s and 3080 s, real time
    assert [p["minutes_restantes"] for p in passages] == [22, 51]
    assert all(p["temps_reel"] for p in passages)
    assert passages[0]["texte"] == "22 min"
    next_dep = dt_util.parse_datetime(state.state)
    assert timedelta(seconds=1335) < next_dep - before < timedelta(seconds=1360)
    assert "heure_theorique" not in passages[0]


async def test_api_key_not_exposed(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """The key never appears in attributes."""
    await _setup(hass, config_entry)
    for state in hass.states.async_all("sensor"):
        assert "test-key" not in str(state.attributes)


@pytest.mark.parametrize("nb", [1, 2, 3, 4, 5])
async def test_number_of_departures(
    hass: HomeAssistant,
    ginko_api: GinkoApiMock,
    config_entry: MockConfigEntry,
    nb: int,
) -> None:
    """At most N passages per line (GAREVIO2 fixture holds 5 per line)."""
    ginko_api.departures["t_gvio1"] = load_fixture("tr_getTempsLieu_GAREVIO2_nb5")
    entry = MockConfigEntry(
        domain=config_entry.domain,
        data=config_entry.data,
        options={**config_entry.options, CONF_NB_DEPARTURES: nb},
    )
    await _setup(hass, entry)
    sent = {d["nb"] for p, d in ginko_api.calls if p == "/TR/getTempsLieu.do"}
    assert sent == {str(nb)}
    state = hass.states.get("sensor.gare_viotte_l5_st_claude")
    assert len(state.attributes["passages"]) == nb
    minutes = [p["minutes_restantes"] for p in state.attributes["passages"]]
    assert minutes == sorted(minutes)
    # One sensor per rank, each showing its own departure
    ranks = [state] + [
        hass.states.get(f"sensor.gare_viotte_l5_st_claude_{r}e_passage")
        for r in range(2, nb + 1)
    ]
    assert all(s is not None for s in ranks)
    assert [s.attributes["minutes_restantes"] for s in ranks] == minutes
    assert hass.states.get(f"sensor.gare_viotte_l5_st_claude_{nb + 1}e_passage") is None


async def test_rank_sensors(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Default N=2: the 2nd departure has its own timestamp sensor."""
    await _setup(hass, config_entry)
    second = hass.states.get(f"{L12}_2e_passage")
    assert second.attributes["rang"] == 2
    assert second.attributes["minutes_restantes"] == 51
    assert second.attributes["texte"] == "51 min"
    assert "passages" not in second.attributes
    first = dt_util.parse_datetime(hass.states.get(L12).state)
    assert dt_util.parse_datetime(second.state) - first == timedelta(seconds=3080 - 1340)


async def test_stale_entities_removed(
    hass: HomeAssistant,
    ginko_api: GinkoApiMock,
    config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Lowering N or removing a stop cleans up entities and devices."""
    entry = MockConfigEntry(
        domain=config_entry.domain,
        data=config_entry.data,
        options={**config_entry.options, CONF_NB_DEPARTURES: 4},
    )
    await _setup(hass, entry)
    assert entity_registry.async_get(f"{L12}_4e_passage")

    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_NB_DEPARTURES: 2,
            CONF_STOPS: ["HBAIGUE1"],
            CONF_STOP_NAMES: {"HBAIGUE1": "Henri Baigue"},
        },
    )
    await hass.async_block_till_done()  # reload through the update listener
    assert entity_registry.async_get(f"{L12}_2e_passage")
    assert entity_registry.async_get(f"{L12}_3e_passage") is None
    assert entity_registry.async_get(f"{L12}_4e_passage") is None
    assert entity_registry.async_get(T1) is None
    devices = dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    assert [d.identifiers for d in devices] == [{(DOMAIN, "HBAIGUE1")}]


async def test_new_line_discovered(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """A line/direction absent at setup becomes a new entity (L3 and L5 here)."""
    ginko_api.departures["t_gvio1"] = load_fixture("tr_getTempsLieu_GAREVIO2_nb5")
    await _setup(hass, config_entry)
    assert hass.states.get("sensor.gare_viotte_l3_campus_crous_universite")
    # The T1 sensor created from the variants is kept, with no departure
    assert hass.states.get(T1).state == STATE_UNKNOWN


async def test_past_departures_excluded(
    hass: HomeAssistant,
    ginko_api: GinkoApiMock,
    config_entry: MockConfigEntry,
) -> None:
    """Passages already gone are dropped (data fetched 6 min ago)."""
    await _setup(hass, config_entry)
    assert len(hass.states.get(T1).attributes["passages"]) == 2
    # Fixture T1: 286 s and 553 s -> only the second is still ahead.
    coordinator = config_entry.runtime_data
    coordinator.data.fetched_at -= timedelta(minutes=6)
    coordinator.async_update_listeners()
    await hass.async_block_till_done()
    passages = hass.states.get(T1).attributes["passages"]
    assert len(passages) == 1
    assert passages[0]["minutes_restantes"] == 3


async def test_text_departure(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """typeDeTemps=2 ('Non desservi') has no time, state stays unknown."""
    ginko_api.departures["t_gvio1"] = load_fixture(
        "tr_getTempsLieu_MISERE07_nb3_non_desservi"
    )
    await _setup(hass, config_entry)
    state = hass.states.get("sensor.gare_viotte_66_besancon_pole_temis")
    assert state.state == STATE_UNKNOWN
    passage = state.attributes["passages"][0]
    assert passage["texte"] == "Non desservi"
    assert passage["heure_estimee"] is None
    assert passage["temps_reel"] is False


async def test_empty_departures(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """No departure at all: entities kept, state unknown."""
    ginko_api.departures["t_gvio1"] = load_fixture("tr_getTempsLieu_BYANSD03_empty")
    await _setup(hass, config_entry)
    state = hass.states.get(T1)
    assert state.state == STATE_UNKNOWN
    assert state.attributes["passages"] == []


async def test_traffic_sensor(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Messages are dispatched per stop through the lines serving it."""
    await _setup(hass, config_entry)
    hb = hass.states.get(TRAFFIC_HB)
    # Messages 33635 (line 12) and 34047 (lines 4, 8) both concern Henri Baigue
    assert hb.state == "2"
    titles = [p["titre"] for p in hb.attributes["perturbations"]]
    assert "Travaux rue Elisée Reclus" in titles
    msg = hb.attributes["perturbations"][0]
    assert "<" not in msg["message"]
    assert hass.states.get("sensor.chemin_francais_infos_trafic").state == "1"
    assert hass.states.get("sensor.gare_viotte_infos_trafic").state == "0"


async def test_auth_failure_starts_reauth(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Expired key at setup -> setup error + reauth flow."""
    ginko_api.invalid_key = True
    config_entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_auth_failure_during_update(
    hass: HomeAssistant,
    ginko_api: GinkoApiMock,
    config_entry: MockConfigEntry,
) -> None:
    """Key expiring while running -> reauth flow, entities become unavailable."""
    await _setup(hass, config_entry)
    ginko_api.invalid_key = True
    await config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(T1).state == STATE_UNAVAILABLE
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_network_error_at_setup(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Network error at setup -> retry later."""
    ginko_api.exc = TimeoutError()
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_unique_ids_stable(
    hass: HomeAssistant,
    ginko_api: GinkoApiMock,
    config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Unique ids are based on stop id + line id + direction."""
    await _setup(hass, config_entry)
    assert entity_registry.async_get(T1).unique_id == "t_gvio1_151_aller"
    assert entity_registry.async_get(TRAFFIC_HB).unique_id == "HBAIGUE1_traffic"


async def test_one_request_per_stop(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Each cycle: one getTempsLieu per stop and a single getMessages."""
    await _setup(hass, config_entry)
    paths = [p for p, _ in ginko_api.calls]
    assert paths.count("/TR/getTempsLieu.do") == 3
    assert paths.count("/TR/getMessages.do") == 1
    msg_call = next(d for p, d in ginko_api.calls if p == "/TR/getMessages.do")
    assert msg_call["idArrets"] == "CFRANCA1~HBAIGUE1~t_gvio1"


def test_html_to_text() -> None:
    """HTML from real messages becomes readable text."""
    msg = load_fixture("tr_getMessages_all")["objets"][5]["texte"]
    text = html_to_text(msg)
    assert "<" not in text
    assert "est déviée" in text
    assert "\n" in text


async def test_brand_images(hass: HomeAssistant) -> None:
    """HA detects the local brand folder (icon shown in the UI)."""
    from homeassistant.loader import async_get_integration

    integration = await async_get_integration(hass, DOMAIN)
    assert integration.has_branding


async def test_expired_key_starts_reauth(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Real response for an expired temporary key (captured the next day)."""
    expired = load_fixture("error_expired_key")
    assert expired["ok"] is False
    await _setup(hass, config_entry)
    ginko_api.stops = ginko_api.messages = expired
    ginko_api.departures = dict.fromkeys(ginko_api.departures, expired)
    await config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(T1).state == STATE_UNAVAILABLE
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]


def test_large_attributes_not_recorded() -> None:
    """Departure lists and traffic message texts stay out of the recorder."""
    from custom_components.ginko.sensor import GinkoDepartureSensor, GinkoTrafficSensor

    assert "passages" in GinkoDepartureSensor._unrecorded_attributes
    assert "perturbations" in GinkoTrafficSensor._unrecorded_attributes
