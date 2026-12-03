"""Shared fixtures: replay real (anonymized) Ginko API responses."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from homeassistant.const import CONF_API_KEY
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.ginko.const import (
    BASE_URL,
    CONF_NB_DEPARTURES,
    CONF_SCAN_INTERVAL,
    CONF_STOP_NAMES,
    CONF_STOPS,
    DOMAIN,
)

FIXTURES = Path(__file__).parent / "fixtures"
API_KEY = "test-key"
USER_STOPS = ["CFRANCA1", "HBAIGUE1", "t_gvio1"]
USER_STOP_NAMES = {
    "CFRANCA1": "Chemin Français",
    "HBAIGUE1": "Henri Baigue",
    "t_gvio1": "Gare Viotte",
}


def load_fixture(name: str) -> Any:
    """Load a JSON fixture."""
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Enable custom integrations in all tests."""


class GinkoApiMock:
    """Route POST requests to fixtures according to path and form data."""

    def __init__(self) -> None:
        """Default routing: the user's three stops."""
        self.invalid_key = False
        self.departures: dict[str, Any] = {
            s: load_fixture(f"tr_getTempsLieu_{s}_nb2") for s in USER_STOPS
        }
        self.lines: dict[str, Any] = {
            s: load_fixture(f"dr_getVariantesDesservantArret_{s}")
            for s in [*USER_STOPS, "t_gvio2", "GAREVIO1", "GAREVIO2"]
        }
        self.messages: Any = load_fixture("tr_getMessages_idArrets_user")
        self.stops: Any = load_fixture("dr_getArrets")
        self.calls: list[tuple[str, dict[str, str]]] = []
        self.exc: Exception | None = None

    def handler(self, path: str) -> Callable[..., Any]:
        async def _handle(method: str, url: Any, data: dict[str, str]) -> Any:
            self.calls.append((path, dict(data)))
            if self.exc is not None:
                raise self.exc
            if self.invalid_key or data.get("apiKey") != API_KEY:
                body = load_fixture("error_invalid_key")
            elif path == "/DR/getArrets.do":
                body = self.stops
            elif path == "/DR/getVariantesDesservantArret.do":
                body = self.lines.get(
                    data["idArret"],
                    load_fixture("dr_getVariantesDesservantArret_unknown"),
                )
            elif path == "/TR/getTempsLieu.do":
                body = self.departures.get(
                    data["idArret"], load_fixture("tr_getTempsLieu_unknown_stop")
                )
            else:
                body = self.messages
            return AiohttpClientMockResponse(method, url, json=body)

        return _handle


@pytest.fixture
def ginko_api(aioclient_mock: AiohttpClientMocker) -> GinkoApiMock:
    """Mock the Ginko API with real fixtures."""
    api = GinkoApiMock()
    for path in (
        "/DR/getArrets.do",
        "/DR/getVariantesDesservantArret.do",
        "/TR/getTempsLieu.do",
        "/TR/getMessages.do",
    ):
        aioclient_mock.post(f"{BASE_URL}{path}", side_effect=api.handler(path))
    return api


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """A config entry with the user's stops."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Ginko",
        data={CONF_API_KEY: API_KEY},
        options={
            CONF_STOPS: USER_STOPS,
            CONF_STOP_NAMES: USER_STOP_NAMES,
            CONF_NB_DEPARTURES: 2,
            CONF_SCAN_INTERVAL: 60,
        },
    )
