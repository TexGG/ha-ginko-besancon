"""Render the dashboard examples (examples/*.yaml) against real fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from homeassistant.core import HomeAssistant
from homeassistant.helpers.template import Template
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import GinkoApiMock

EXAMPLES = Path(__file__).parent.parent / "examples"


def _markdown(name: str) -> str:
    card = yaml.safe_load((EXAMPLES / name).read_text(encoding="utf-8"))
    card = card.get("card", card)
    assert card["type"] == "markdown"
    return card["content"]


async def _render(hass: HomeAssistant, entry: MockConfigEntry, name: str) -> str:
    hass.config.language = "fr"
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    out = Template(_markdown(name), hass).async_render(parse_result=False)
    print(out)  # visible with pytest -s
    return out


def test_examples_are_valid_yaml() -> None:
    """Every example is a single card with a type."""
    files = sorted(EXAMPLES.glob("*.yaml"))
    assert len(files) == 4
    for f in files:
        assert "type" in yaml.safe_load(f.read_text(encoding="utf-8"))


async def test_markdown_departures(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Stops grouped, one bullet per line, 'N min · N min'."""
    out = await _render(hass, config_entry, "02_markdown_prochains_passages.yaml")
    lines = out.splitlines()
    # One line per stop heading and per line, blank line between stops
    assert lines[:4] == [
        "**🚏 Chemin Français**",
        "",
        "- **8** → Espace Valentin : 10 min · 25 min",
        "",
    ]
    assert "**🚏 Henri Baigue**" in lines
    assert "- **12** → Prés de Vaux : 22 min · 51 min" in lines
    assert "- **8** → Centre-ville - Battant : 11 min · 24 min" in lines
    assert "- **T1** → Gare Viotte : 5 min · 9 min" in lines
    assert sum(line.startswith("- **") for line in lines) == 4
    assert lines[-1].startswith("<sub>")
    assert "{" not in out


async def test_markdown_departures_theoretical(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Theoretical times get an asterisk, text times are shown as is."""
    ginko_api.departures["t_gvio1"] = {
        "ok": True,
        "objets": {
            "nomExact": "Gare Viotte",
            "listeTemps": [
                {**t, "fiable": False}
                for t in ginko_api.departures["t_gvio1"]["objets"]["listeTemps"]
            ],
        },
    }
    out = await _render(hass, config_entry, "02_markdown_prochains_passages.yaml")
    assert "- **T1** → Gare Viotte : 5 min* · 9 min*" in out.splitlines()


async def test_markdown_table(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """A well-formed Markdown table: header, separator, one row per line."""
    out = await _render(hass, config_entry, "03_markdown_tableau.yaml")
    rows = [line for line in out.splitlines() if line.startswith("|")]
    assert rows[0] == "| Arrêt | Ligne | Direction | Prochains passages |"
    assert rows[1] == "|:--|:--:|:--|:--|"
    assert len(rows) == 6
    # A Markdown table must not contain blank lines between its rows
    table = out[out.index(rows[0]) : out.index(rows[-1]) + len(rows[-1])]
    assert "\n\n" not in table
    assert "| Henri Baigue | **12** | Prés de Vaux | 22 min · 51 min |" in rows


async def test_traffic_block(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry
) -> None:
    """Traffic messages of the stop, with icon, lines and link."""
    out = await _render(hass, config_entry, "04_infos_trafic_conditionnel.yaml")
    lines = out.splitlines()
    i = lines.index("🕒 **Travaux rue Elisée Reclus** (ligne 12)")
    assert lines[i + 1] == ""  # title and message are separate paragraphs
    assert lines[i + 2].startswith("La ligne 12 sera déviée")
    assert "ℹ️ **Fêtes de fin d'année - du 28/11 au 20/12** (lignes 4, 8)" in lines
    assert "[En savoir plus](https://" in out
    assert "<" not in out.replace("<sub>", "")


@pytest.mark.parametrize("name", ["02_markdown_prochains_passages.yaml"])
async def test_markdown_no_data(
    hass: HomeAssistant, ginko_api: GinkoApiMock, config_entry: MockConfigEntry, name: str
) -> None:
    """No departure at all: the card still renders."""
    for stop in ginko_api.departures:
        ginko_api.departures[stop] = {"ok": True, "objets": {"listeTemps": []}}
    out = await _render(hass, config_entry, name)
    assert "- **12** → Prés de Vaux : aucun passage" in out.splitlines()


def test_readme_matches_examples() -> None:
    """The YAML blocks of the README are the example files (comments removed)."""
    readme = (EXAMPLES.parent / "README.md").read_text(encoding="utf-8")
    for f in sorted(EXAMPLES.glob("*.yaml")):
        body = "\n".join(
            line for line in f.read_text(encoding="utf-8").splitlines()
            if not line.startswith("#")
        ).strip()
        assert f"```yaml\n{body}\n```" in readme, f.name
