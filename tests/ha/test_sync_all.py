"""sync_automations für mehrere Module: einmal lesen, einmal schreiben, einmal neu laden."""

import asyncio
import os
from unittest.mock import patch

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.util.yaml import dump, load_yaml
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

import custom_components.xtreme_house as xh
from custom_components.xtreme_house.binding import make_binding

LAMP = [{"module": "relais16", "channel": 2, "kind": "ch"}]
OWN = {"id": "eigene", "alias": "Eigene", "triggers": [{"trigger": "time", "at": "07:00:00"}], "actions": []}


def _setup(hass, tmp_path):
    hass.config.config_dir = str(tmp_path)
    mqtt = MockConfigEntry(domain="mqtt")
    mqtt.add_to_hass(hass)
    registry = er.async_get(hass)
    registry.async_get_or_create("light", "mqtt", "relais16_ch02", config_entry=mqtt, original_name="Lampe")
    entries = []
    for key, bound in (("xh16io", True), ("xhir_1", True), ("relais16", False)):
        if bound:
            registry.async_get_or_create("binary_sensor", "mqtt", f"{key}_ch03", config_entry=mqtt, original_name="Taste")
        entry = MockConfigEntry(
            domain="xtreme_house", unique_id=key, title=f"Modul {key}",
            options={"bindings": [make_binding(3, "single", "toggle", LAMP)] if bound else [], "extra": key})
        entry.add_to_hass(hass)
        entries.append(entry)
    path = os.path.join(tmp_path, "automations.yaml")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(dump([OWN]))
    return entries, path


async def test_all_modules_in_one_go(hass, tmp_path):
    entries, path = _setup(hass, tmp_path)
    reloads = async_mock_service(hass, "automation", "reload")
    with patch("homeassistant.util.yaml.load_yaml", side_effect=load_yaml) as reads:
        await xh.async_sync_automations(hass, entries)
    assert (reads.call_count, len(reloads)) == (1, 1)
    autos = load_yaml(path)
    assert autos[0] == OWN
    assert [a["alias"] for a in autos[1:]] == ["xtreme house: Modul xh16io", "xtreme house: Modul xhir_1"]
    assert [bool(e.options["written"]) for e in entries] == [True, True, False]
    assert [e.options["extra"] for e in entries] == ["xh16io", "xhir_1", "relais16"]

    # Ohne Änderung bleibt die Datei unberührt, eine eigene Änderung übersteht den nächsten Lauf
    before = os.stat(path)
    await xh.async_sync_automations(hass, entries)
    after = os.stat(path)
    assert (after.st_ino, after.st_mtime_ns) == (before.st_ino, before.st_mtime_ns)
    autos[1]["actions"][0]["choose"][0]["alias"] = "von mir"
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(dump(autos))
    notes = async_mock_service(hass, "persistent_notification", "create")
    await xh.async_sync_automations(hass, entries)
    assert load_yaml(path)[1]["actions"][0]["choose"][0]["alias"] == "von mir"
    assert all(n.data["notification_id"] == "xtreme_house_xh16io_hinweise" for n in notes)


async def test_same_result_as_one_by_one(hass, tmp_path):
    entries, path = _setup(hass, tmp_path)
    async_mock_service(hass, "automation", "reload")
    for entry in entries:
        await xh.async_sync_automations(hass, [entry])
    single = open(path, encoding="utf-8").read()
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(dump([OWN]))
    for entry in entries:
        hass.config_entries.async_update_entry(entry, options={**entry.options, "written": {}})
    await xh.async_sync_automations(hass, entries)
    assert open(path, encoding="utf-8").read() == single


async def test_failed_write_keeps_file(hass, tmp_path):
    entries, path = _setup(hass, tmp_path)
    reloads = async_mock_service(hass, "automation", "reload")
    before = open(path, encoding="utf-8").read()
    with patch("homeassistant.util.file.write_utf8_file_atomic", side_effect=OSError), pytest.raises(OSError):
        await xh.async_sync_automations(hass, entries)
    assert open(path, encoding="utf-8").read() == before
    assert not reloads and not any("written" in e.options for e in entries)


async def test_parallel_calls_wait(hass, tmp_path):
    entries, path = _setup(hass, tmp_path)
    async_mock_service(hass, "automation", "reload")
    await asyncio.gather(*(xh.async_sync_automations(hass, [e]) for e in entries))
    assert len(load_yaml(path)) == 3
