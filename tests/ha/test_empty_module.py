"""Eingangsmodul ohne eingerichtete Kanäle: hinzufügen klappt, Zuordnungen kommen später."""

from unittest.mock import patch

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

import custom_components.xtreme_house  # noqa: F401  damit Home Assistant die Integration findet

KEY = "xh16io-16-kanal-eingang"


def _module(hass, channel=False):
    entry = MockConfigEntry(domain="mqtt")
    entry.add_to_hass(hass)
    reg = dr.async_get(hass)
    common = {"config_entry_id": entry.entry_id, "manufacturer": "xtreme house", "model": "16 Channel I/O"}
    reg.async_get_or_create(identifiers={("mqtt", KEY)}, name="16 Kanal Eingang Modul 2", **common)
    if channel:
        device = reg.async_get_or_create(identifiers={("mqtt", f"{KEY}_ch01")}, name="Licht", **common)
        er.async_get(hass).async_get_or_create(
            "event", "mqtt", f"{KEY}_ch01_single", config_entry=entry, device_id=device.id, original_name="Einzel"
        )


async def _confirm(hass):
    flow = await hass.config_entries.flow.async_init(
        "xtreme_house",
        context={"source": "discovery"},
        data={"key": KEY, "name": "16 Kanal Eingang Modul 2", "channels": 0},
    )
    assert flow["step_id"] == "confirm"
    with patch("custom_components.xtreme_house.async_setup_entry", return_value=True):
        return await hass.config_entries.flow.async_configure(flow["flow_id"], {})


async def test_without_channels(hass):
    _module(hass)
    result = await _confirm(hass)
    assert result["type"] == "create_entry"
    assert result["title"] == "16 Kanal Eingang Modul 2"
    assert result["result"].unique_id == KEY
    assert result["options"] == {"bindings": []}


async def test_with_channels_still_asks(hass):
    _module(hass, channel=True)
    result = await _confirm(hass)
    assert (result["type"], result["step_id"]) == ("form", "setup_mode")
