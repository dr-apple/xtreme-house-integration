"""Eingangsmodul ab 0.1.39: Taster mit gleichem Raum und Namen stehen in einem gemeinsamen Gerät."""

import json
from datetime import timedelta

from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_mqtt_message, async_fire_time_changed

from custom_components.xtreme_house import _device_name
from custom_components.xtreme_house.discovery import async_find_modules, async_own_devices
from custom_components.xtreme_house.entity_ids import EntityIds

KEY = "xh16io-t"


def _send(hass, num, ident, device, name, room="Wohnzimmer"):
    """Ein Taster, wie ihn die Firmware anmeldet: Tastenzustand und Ereignis."""
    uid = f"{KEY}_ch{num:02}"
    dev = {"identifiers": [ident], "name": device, "manufacturer": "xtreme house", "model": "Taster (Licht)", "suggested_area": room}
    base = {"has_entity_name": True, "device": dev}
    async_fire_mqtt_message(hass, f"homeassistant/binary_sensor/{uid}/config", json.dumps(
        {**base, "name": name, "unique_id": uid, "state_topic": f"{uid}/state"}))
    async_fire_mqtt_message(hass, f"homeassistant/event/{uid}_single/config", json.dumps(
        {**base, "name": f"{name} Einzel" if name else "Einzel", "unique_id": f"{uid}_single", "state_topic": f"{uid}/e",
         "event_types": ["single"], "device_class": "button"}))


async def _settle(hass):
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=30))
    await hass.async_block_till_done(wait_background_tasks=True)


def _state(hass):
    devreg, entreg = dr.async_get(hass), er.async_get(hass)
    return {e.entity_id: next(iter(devreg.async_get(e.device_id).identifiers))[1]
            for e in entreg.entities.values() if e.unique_id.startswith(KEY)}


async def test_single_devices_become_one_and_back(hass, mqtt_mock, tmp_path):
    hass.config.config_dir = str(tmp_path)
    (tmp_path / "automations.yaml").write_text("[]")
    for num in (1, 2):
        _send(hass, num, f"{KEY}_ch{num:02}", f"Licht {num}", None)
    _send(hass, 3, f"{KEY}_ch03", "Licht Stehlampe", None)
    await hass.async_block_till_done()
    ids = EntityIds(hass)
    ids.async_start()
    await _settle(hass)
    before = _state(hass)
    assert "event.wohnzimmer_licht_2_einzel" in before or "event.licht_2_einzel" in before

    for num in (1, 2):
        _send(hass, num, f"{KEY}_g01", "Licht", str(num))
    await _settle(hass)
    after = _state(hass)
    assert set(after) == set(before)  # keine Entity-ID ändert sich
    assert {i: d for i, d in after.items() if "stehlampe" not in i} == {i: f"{KEY}_g01" for i in before if "stehlampe" not in i}
    assert async_own_devices(hass).get(f"{KEY}_ch01") is None
    assert async_own_devices(hass).get(f"{KEY}_ch02") is None
    assert async_own_devices(hass).get(f"{KEY}_ch03") is not None
    group = async_own_devices(hass).get(f"{KEY}_g01")
    assert ar.async_get(hass).async_get_area(group.area_id).name == "Wohnzimmer"
    for entity_id in after:  # leben noch und heißen wie vorher
        assert hass.states.get(entity_id) is not None
    two = next(i for i in after if "licht_2_einzel" in i)
    assert hass.states.get(two).attributes["friendly_name"] == "Licht 2 Einzel"
    assert hass.states.get(two).attributes["device_class"] == "button"
    async_fire_mqtt_message(hass, f"{KEY}_ch02/e", json.dumps({"event_type": "single"}))
    await hass.async_block_till_done()
    assert hass.states.get(two).state != "unknown"

    modules = async_find_modules(hass)
    assert [(m.key, [(c.number, c.name, c.area) for c in m.channels]) for m in modules] == [
        (KEY, [(1, "Licht 1", "Wohnzimmer"), (2, "Licht 2", "Wohnzimmer"), (3, "Licht Stehlampe", "Wohnzimmer")])]
    assert _device_name(hass, two) == "Licht 2"

    for num in (1, 2):  # Firmware zurück: wieder einzeln
        _send(hass, num, f"{KEY}_ch{num:02}", f"Licht {num}", None)
    await _settle(hass)
    assert _state(hass) == before
    assert async_own_devices(hass).get(f"{KEY}_g01") is None
