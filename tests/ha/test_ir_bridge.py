"""IR Bridge: je Gerätename ein Gerät, jeder gespeicherte Befehl ist Taster (Empfang) und Ziel (Senden)."""

import os

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util.yaml import load_yaml
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.xtreme_house import async_sync_automations
from custom_components.xtreme_house.binding import action_for, make_binding
from custom_components.xtreme_house.discovery import async_find_modules


def _setup(hass):
    mqtt = MockConfigEntry(domain="mqtt")
    mqtt.add_to_hass(hass)
    devices, registry = dr.async_get(hass), er.async_get(hass)

    def add(ident, name, model, entities):
        device = devices.async_get_or_create(
            config_entry_id=mqtt.entry_id, identifiers={("mqtt", ident)}, name=name, manufacturer="xtreme house", model=model)
        for domain, uid, original in entities:
            registry.async_get_or_create(domain, "mqtt", uid, config_entry=mqtt, device_id=device.id, original_name=original)

    add("xhir_1", "IR Bridge", "IR Bridge", [("button", "xhir_1_reboot", "Neustart"), ("update", "xhir_1_fw", "Firmware")])
    for ident, device, codes in (("xhir_1_g01_3fa2", "Weihnachtsbaumkerzen", ((1, "Power"), (2, "Flackern"))),
                                 ("xhir_1_g02", "Fernseher", ((17, "Lauter"),))):
        entities = []
        for num, name in codes:
            uid = f"xhir_1_ch{num:02d}"
            entities += [("event", f"{uid}_long", f"{name} Lang"), ("event", f"{uid}_single", f"{name} Einzel"),
                         ("button", f"{uid}_send", name), ("binary_sensor", uid, f"{name} Empfang")]
        add(ident, device, "IR Bridge", entities)
    add("relais16_ch02", "Lampe", "16-Kanal Relais", [("light", "relais16_ch02", None)])
    add("xhdc_1_ch01", "Sofa", "DC-Dimmer Kanal", [("light", "xhdc_1_ch01", None)])
    return registry


async def _sync(hass, tmp_path, key, bindings):
    hass.config.config_dir = str(tmp_path)
    async_mock_service(hass, "automation", "reload")
    entry = MockConfigEntry(domain="xtreme_house", unique_id=key, title=key, options={"bindings": bindings})
    entry.add_to_hass(hass)
    await async_sync_automations(hass, [entry])
    return load_yaml(os.path.join(tmp_path, "automations.yaml"))[0]


async def test_module(hass):
    _setup(hass)
    module = next(m for m in async_find_modules(hass) if m.key == "xhir_1")
    assert [m.key for m in async_find_modules(hass) if m.key.startswith("xhir")] == ["xhir_1"]
    assert module.name == "IR Bridge"
    assert [(c.number, c.name, c.kind) for c in module.channels] == [
        (1, "Weihnachtsbaumkerzen Power", "ir"), (2, "Weihnachtsbaumkerzen Flackern", "ir"), (17, "Fernseher Lauter", "ir")]
    assert action_for(1, "rl") == "open" and action_for(1, "rl", False) == "toggle"


async def test_remote_controls_light_and_dimmer(hass, tmp_path):
    registry = _setup(hass)
    lamp = [{"module": "relais16", "channel": 2, "kind": "ch"}]
    sofa = [{"module": "xhdc_1", "channel": 1, "kind": "dm"}]
    auto = await _sync(hass, tmp_path, "xhir_1", [
        make_binding(1, "single", "toggle", lamp), make_binding(17, "single", "toggle", sofa), make_binding(17, "long", "dim_auto", sofa)])
    triggers = {t["id"]: t for t in auto["triggers"]}
    get = registry.async_get_entity_id
    assert triggers["ch01_single"]["entity_id"] == get("binary_sensor", "mqtt", "xhir_1_ch01")
    # Mit langem Druck zählt der kurze erst beim Loslassen
    assert triggers["ch17_single"]["entity_id"] == get("event", "mqtt", "xhir_1_ch17_single")
    assert triggers["ch17_long"]["entity_id"] == get("binary_sensor", "mqtt", "xhir_1_ch17")
    branch = {b["conditions"][0]["id"]: b for b in auto["actions"][0]["choose"]}
    assert branch["ch01_single"]["sequence"][0]["action"] == "light.toggle"
    assert get("event", "mqtt", "xhir_1_ch17_long") in str(branch["ch17_long"])


async def test_button_sends_ir(hass, tmp_path):
    registry = _setup(hass)
    mqtt = hass.config_entries.async_entries("mqtt")[0]
    registry.async_get_or_create("binary_sensor", "mqtt", "xh16io_ch03", config_entry=mqtt, original_name="Taster")
    auto = await _sync(hass, tmp_path, "xh16io", [
        make_binding(3, "single", "toggle", [{"module": "xhir_1", "channel": 1, "kind": "ir"}])])
    branch = auto["actions"][0]["choose"][0]
    assert branch["sequence"] == [
        {"action": "button.press", "data": {"entity_id": registry.async_get_entity_id("button", "mqtt", "xhir_1_ch01_send")}}]
    assert branch["alias"] == "Weihnachtsbaumkerzen Power senden"
