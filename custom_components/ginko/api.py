"""Asynchronous client for the Ginko REST API (https://api.ginko.voyage)."""

from __future__ import annotations

import asyncio
import html
import re
from dataclasses import dataclass, field
from typing import Any

import aiohttp

from .const import BASE_URL, MAX_NB_DEPARTURES, MIN_NB_DEPARTURES, REQUEST_TIMEOUT


class GinkoError(Exception):
    """Base error for the Ginko API."""


class GinkoConnectionError(GinkoError):
    """Network error, timeout or unexpected HTTP/JSON response."""


class GinkoAuthError(GinkoError):
    """The API key is missing, invalid or expired."""


class GinkoApiError(GinkoError):
    """The API answered ``ok: false`` for another reason (e.g. unknown stop)."""


@dataclass(frozen=True, slots=True)
class Stop:
    """A physical stop (from /DR/getArrets.do)."""

    id: str
    name: str


@dataclass(slots=True)
class LineDirection:
    """A line and direction (sensAller) serving a stop."""

    line_id: str
    line_number: str
    sens_aller: bool
    destinations: list[str] = field(default_factory=list)
    line_name: str = ""
    background_color: str = ""
    text_color: str = ""
    tram: bool = False

    @property
    def key(self) -> str:
        """Stable key of this line/direction."""
        return f"{self.line_id}_{'aller' if self.sens_aller else 'retour'}"

    @property
    def destination(self) -> str:
        """Display destination (all known destinations joined)."""
        return " / ".join(self.destinations)


@dataclass(frozen=True, slots=True)
class Departure:
    """A next departure (FormTempsAttente) at a stop."""

    stop_id: str
    line_id: str
    line_number: str
    sens_aller: bool
    destination: str
    text: str
    seconds: int
    time_type: int
    realtime: bool
    background_color: str = ""
    text_color: str = ""
    tram: bool = False

    @property
    def key(self) -> str:
        """Key of the line/direction this departure belongs to."""
        return f"{self.line_id}_{'aller' if self.sens_aller else 'retour'}"


@dataclass(frozen=True, slots=True)
class TrafficMessage:
    """A traffic message (FormMessage)."""

    id: int
    title: str
    text: str
    url: str
    state: int
    line_ids: tuple[str, ...]
    stop_ids: tuple[str, ...]


_BLOCK_TAGS = re.compile(r"<\s*(br|/p|/div|/tr|/li|/h\d)\b[^>]*>", re.IGNORECASE)
_TAGS = re.compile(r"<[^>]+>")
_SPACES = re.compile(r"[ \t ]+")
_BLANK_LINES = re.compile(r"\s*\n\s*")


def html_to_text(value: str) -> str:
    """Convert the HTML returned by the API to plain text."""
    text = _BLOCK_TAGS.sub("\n", value)
    text = _TAGS.sub("", text)
    text = html.unescape(text)
    text = _SPACES.sub(" ", text)
    return _BLANK_LINES.sub("\n", text).strip()


def _is_auth_message(msg: str) -> bool:
    lowered = msg.lower()
    return "clé" in lowered or "cle api" in lowered or "apikey" in lowered


class GinkoApiClient:
    """Client for the Ginko REST API."""

    def __init__(self, session: aiohttp.ClientSession, api_key: str) -> None:
        """Initialize the client."""
        self._session = session
        self._api_key = api_key

    async def _request(self, path: str, params: dict[str, str] | None = None) -> Any:
        """POST a request (keeps the key out of URLs/logs) and unwrap ``objets``."""
        data = {"apiKey": self._api_key, **(params or {})}
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                resp = await self._session.post(f"{BASE_URL}{path}", data=data)
                resp.raise_for_status()
                payload = await resp.json(content_type=None)
        except TimeoutError as err:
            raise GinkoConnectionError(f"Timeout calling {path}") from err
        except aiohttp.ClientResponseError as err:
            raise GinkoConnectionError(f"HTTP {err.status} calling {path}") from err
        except (aiohttp.ClientError, ValueError) as err:
            raise GinkoConnectionError(
                f"Error calling {path}: {type(err).__name__}"
            ) from err

        if not isinstance(payload, dict) or "ok" not in payload:
            raise GinkoConnectionError(f"Unexpected response from {path}")
        if not payload["ok"]:
            msg = str(payload.get("msg", ""))
            if _is_auth_message(msg):
                raise GinkoAuthError(msg)
            raise GinkoApiError(msg)
        return payload.get("objets")

    async def async_get_stops(self) -> list[Stop]:
        """Return all stops (/DR/getArrets.do), sorted by name."""
        objets = await self._request("/DR/getArrets.do")
        return [Stop(id=str(o["id"]), name=str(o["nom"])) for o in objets or []]

    async def async_get_stop_lines(self, stop_id: str) -> list[LineDirection]:
        """Return lines/directions serving a stop (/DR/getVariantesDesservantArret.do)."""
        objets = await self._request(
            "/DR/getVariantesDesservantArret.do", {"idArret": stop_id}
        )
        result: dict[str, LineDirection] = {}
        for line in objets or []:
            for variant in line.get("variantes", []):
                direction = LineDirection(
                    line_id=str(line["id"]),
                    line_number=str(line.get("numLignePublic", line["id"])),
                    sens_aller=bool(variant.get("sensAller")),
                    line_name=str(line.get("libellePublic", "")),
                    background_color=str(line.get("couleurFond", "")),
                    text_color=str(line.get("couleurTexte", "")),
                    tram=line.get("modeTransport") == 1,
                )
                existing = result.setdefault(direction.key, direction)
                destination = str(variant.get("destination", ""))
                if destination and destination not in existing.destinations:
                    existing.destinations.append(destination)
        return list(result.values())

    async def async_get_departures(self, stop_id: str, nb: int) -> list[Departure]:
        """Return the next departures at a stop (/TR/getTempsLieu.do)."""
        nb = max(MIN_NB_DEPARTURES, min(MAX_NB_DEPARTURES, nb))
        objets = await self._request(
            "/TR/getTempsLieu.do", {"idArret": stop_id, "nb": str(nb)}
        )
        departures: list[Departure] = []
        for t in (objets or {}).get("listeTemps", []):
            departures.append(
                Departure(
                    stop_id=str(t.get("idArret", stop_id)),
                    line_id=str(t["idLigne"]),
                    line_number=str(t.get("numLignePublic", t["idLigne"])),
                    sens_aller=bool(t.get("sensAller")),
                    destination=str(t.get("destination", "")),
                    text=str(t.get("temps", "")),
                    seconds=int(t.get("tempsEnSeconde", 0)),
                    time_type=int(t.get("typeDeTemps", 0)),
                    realtime=bool(t.get("fiable")),
                    background_color=str(t.get("couleurFond", "")),
                    text_color=str(t.get("couleurTexte", "")),
                    tram=t.get("modeTransport") == 1,
                )
            )
        return departures

    async def async_get_messages(self, stop_ids: list[str]) -> list[TrafficMessage]:
        """Return traffic messages for these stops (/TR/getMessages.do).

        The ``idArrets`` filter returns messages targeting the stops and
        whole-line messages of the lines serving them.
        """
        objets = await self._request(
            "/TR/getMessages.do", {"idArrets": "~".join(stop_ids)}
        )
        return [
            TrafficMessage(
                id=int(m["id"]),
                title=html_to_text(str(m.get("titre", ""))),
                text=html_to_text(str(m.get("texte", ""))),
                url=str(m.get("url", "")),
                state=int(m.get("etat", 0)),
                line_ids=tuple(str(x) for x in m.get("lignes", [])),
                stop_ids=tuple(str(x) for x in m.get("arrets", [])),
            )
            for m in objets or []
        ]
