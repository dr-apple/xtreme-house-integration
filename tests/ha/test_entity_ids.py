"""Entity-IDs folgen Raum und Name des Geräts."""

import json
from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.yaml import dump, load_yaml
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_mqtt_message,
    async_fire_time_changed,
    async_mock_service,
)

import custom_components.xtreme_house as xh
from custom_components.xtreme_house.binding import make_binding
from custom_components.xtreme_house.entity_ids import EntityIds

MAKER = "xtreme house"


class Rig:
    def __init__(self, hass, tmp_path):
        self.hass = hass
        hass.config.config_dir = str(tmp_path)
        self.path = tmp_path / "automations.yaml"
        self.path.write_text(dump([]))
        self.dev, self.ent, self.area = dr.async_get(hass), er.async_get(hass), ar.async_get(hass)
        self.entry = MockConfigEntry(domain="mqtt")
        self.entry.add_to_hass(hass)
        self.ids = EntityIds(hass)

    def device(self, ident="xhs60_1", name="iPlug S60", room=None, maker=MAKER):
        device = self.dev.async_get_or_create(
            config_entry_id=self.entry.entry_id, identifiers={("mqtt", ident)}, manufacturer=maker, name=name)
        if room:
            self.dev.async_update_device(device.id, area_id=self.area.async_get_or_create(room).id)
        return device

    def entity(self, device, uid, domain="switch", name=None):
        return self.ent.async_get_or_create(
            domain, "mqtt", uid, config_entry=self.entry, device_id=device.id, original_name=name, has_entity_name=True,
            object_id_base=name)

    def id(self, uid, domain="switch"):
        return self.ent.async_get_entity_id(domain, "mqtt", uid)


@pytest.fixture
def rig(hass, tmp_path):
    return Rig(hass, tmp_path)


async def test_first_run_keeps_everything_then_follows(rig):
    device = rig.device()
    rig.entity(device, "a")
    rig.entity(device, "b", "sensor", "Stromstärke")
    await rig.ids.async_run()
    assert rig.id("a") == "switch.iplug_s60"  # Bestand bleibt
    rig.dev.async_update_device(device.id, area_id=rig.area.async_create("Küche").id, name="Backofen")
    await rig.ids.async_run()
    assert (rig.id("a"), rig.id("b", "sensor")) == ("switch.kueche_backofen", "sensor.kueche_backofen_stromstaerke")
    rig.dev.async_update_device(device.id, name_by_user="Spülmaschine")
    await rig.ids.async_run()
    assert rig.id("a") == "switch.kueche_spuelmaschine"
    # Nach einem Neustart gilt der gespeicherte Stand
    again = EntityIds(rig.hass)
    rig.ent.async_update_entity(rig.id("a"), new_entity_id="switch.meiner")
    await again.async_run()
    assert rig.id("a") == "switch.meiner"
    rig.dev.async_update_device(device.id, name_by_user="Herd")
    await again.async_run()
    assert (rig.id("a"), rig.id("b", "sensor")) == ("switch.meiner", "sensor.kueche_herd_stromstaerke")


async def test_new_device_and_same_name(rig):
    await rig.ids.async_run()
    for n in (1, 2):
        rig.entity(rig.device(f"xhs60_{n}", "Tür", "Büro"), f"neu{n}")
    other = rig.device("fremd", "Tür", "Büro", maker="andere")
    rig.entity(other, "fremd")
    before = rig.id("fremd")
    await rig.ids.async_run()
    assert [rig.id("neu1"), rig.id("neu2")] == ["switch.buero_tuer", "switch.buero_tuer_2"]
    assert rig.id("fremd") == before
    await rig.ids.async_run()
    assert [rig.id("neu1"), rig.id("neu2")] == ["switch.buero_tuer", "switch.buero_tuer_2"]


async def test_used_elsewhere_only_notifies(rig, tmp_path):
    device = rig.device(room="Küche")
    rig.entity(device, "a")
    rig.entity(device, "b", "sensor", "Leistung")
    await rig.ids.async_run()
    old = rig.id("a")
    (tmp_path / "packages").mkdir()
    (tmp_path / "packages" / "x.yaml").write_text("t: '{{ states." + old + ".state }}'\n")
    rig.dev.async_update_device(device.id, name="Backofen")
    with patch("homeassistant.components.persistent_notification.async_create") as note:
        await rig.ids.async_run()
        await rig.ids.async_run()
    assert rig.id("a") == old and rig.id("b", "sensor") == "sensor.kueche_backofen_leistung"
    assert note.call_count == 1 and "packages/x.yaml" in note.call_args.args[1] and "switch.kueche_backofen" in note.call_args.args[1]
    result = await rig.ids.async_all(False)
    assert result["used"][old] == {"new": "switch.kueche_backofen", "in": ["packages/x.yaml"]} and not result["renamed"]


async def _linked(rig):
    """Taster schaltet Lampe über die eigene Automation, daneben eine fremde Automation."""
    taste = rig.device("xh16io_ch03", "Taste")
    rig.entity(taste, "xh16io_ch03", "binary_sensor")
    lampe = rig.device("relais16_ch02", "Lampe")
    rig.entity(lampe, "relais16_ch02", "light")
    entry = MockConfigEntry(domain="xtreme_house", unique_id="xh16io", title="Eingang", options={"bindings": [
        make_binding(3, "single", "toggle", [{"module": "relais16", "channel": 2, "kind": "ch"}])]})
    entry.add_to_hass(rig.hass)
    rig.path.write_text(dump([{"id": "eigene", "alias": "Eigene", "triggers": [], "actions": []}]))
    async_mock_service(rig.hass, "automation", "reload")
    await xh.async_sync_automations(rig.hass, [entry])
    await rig.ids.async_run()
    return taste, lampe, entry


async def _load_automations(rig):
    from homeassistant.components.automation import DATA_COMPONENT

    class Auto:
        def __init__(self, cfg):
            self.unique_id, self.name, self.raw_config = cfg["id"], cfg["alias"], cfg

    rig.hass.data[DATA_COMPONENT] = type("C", (), {"entities": [Auto(a) for a in load_yaml(str(rig.path))]})()


async def test_own_automation_moves_along(rig):
    taste, lampe, entry = await _linked(rig)
    await _load_automations(rig)
    for device, room in ((taste, "Küche"), (lampe, "Büro")):
        rig.dev.async_update_device(device.id, area_id=rig.area.async_create(room).id)
    await rig.ids.async_run()
    text = rig.path.read_text()
    assert "binary_sensor.kueche_taste" in text and "light.buero_lampe" in text
    assert "light.lampe" not in text and "binary_sensor.taste" not in text
    assert load_yaml(str(rig.path))[0]["id"] == "eigene"
    # Der nächste Abgleich erkennt die Teile weiter als eigene und ändert nichts
    notes = async_mock_service(rig.hass, "persistent_notification", "create")
    await xh.async_sync_automations(rig.hass, [entry])
    assert rig.path.read_text() == text and not notes


async def test_failed_write_rolls_back(rig):
    taste, lampe, entry = await _linked(rig)
    await _load_automations(rig)
    before = rig.path.read_text()
    rig.dev.async_update_device(lampe.id, name="Neu")
    with patch("homeassistant.util.file.write_utf8_file_atomic", side_effect=OSError):
        await rig.ids.async_run()
    assert rig.id("relais16_ch02", "light") == "light.lampe" and rig.path.read_text() == before


async def test_service_changes_existing(rig):
    device = rig.device(name="Backofen", room="Küche")
    rig.entity(device, "a")
    rig.ent.async_update_entity(rig.id("a"), new_entity_id="switch.iplug_s60")
    shown = await rig.ids.async_all(False)
    assert shown == {"applied": False, "renamed": {"switch.iplug_s60": "switch.kueche_backofen"}, "used": {}}
    assert rig.id("a") == "switch.iplug_s60"
    await rig.ids.async_all(True)
    assert rig.id("a") == "switch.kueche_backofen"
    rig.dev.async_update_device(device.id, name="Herd")
    await rig.ids.async_run()
    assert rig.id("a") == "switch.kueche_herd"


async def test_room_from_device(hass, tmp_path, mqtt_mock):
    rig = Rig(hass, tmp_path)
    device = rig.device(name="Backofen")
    rig.entity(device, "a")
    rig.ids.async_start()
    await hass.async_block_till_done()

    async def room(name):
        payload = {"device": {"identifiers": ["xhs60_1"], "manufacturer": MAKER, "suggested_area": name}}
        async_fire_mqtt_message(hass, "homeassistant/text/xhs60_1/config", json.dumps(payload))
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=30))
        await hass.async_block_till_done(wait_background_tasks=True)
        area = rig.dev.async_get(device.id).area_id
        return area and rig.area.async_get_area(area).name

    assert await room("Küche") == "Küche" and rig.id("a") == "switch.kueche_backofen"
    assert await room("Flur") == "Flur" and rig.id("a") == "switch.flur_backofen"
    rig.dev.async_update_device(device.id, area_id=rig.area.async_create("Keller").id)
    assert await room("Garage") == "Keller" and rig.id("a") == "switch.keller_backofen"  # in HA gewählt


async def test_service_registered(hass, tmp_path, mqtt_mock):
    hass.config.config_dir = str(tmp_path)
    assert await xh.async_setup(hass, {})
    result = await hass.services.async_call("xtreme_house", "rename_entities", {}, blocking=True, return_response=True)
    assert result == {"applied": False, "renamed": {}, "used": {}}


def _firmware(rig, key="xh1l_1", disabled=True):
    """Wie im Betrieb: zuerst die Anzeige aus der Firmware, dann die der Integration am selben Gerät."""
    config = MockConfigEntry(domain="xtreme_house", unique_id=key)
    config.add_to_hass(rig.hass)
    device = rig.device(key, "Pumpe", "Labor")
    rig.entity(device, f"{key}_fw", "update", "Firmware")
    rig.ent.async_get_or_create(
        "update", "xtreme_house", f"{key}_firmware", config_entry=config, device_id=device.id,
        original_name="Firmware", has_entity_name=True, object_id_base="Firmware")
    if disabled:
        rig.ent.async_update_entity(rig.id(f"{key}_fw", "update"), disabled_by=er.RegistryEntryDisabler.INTEGRATION)
    return device, lambda: rig.ent.async_get_entity_id("update", "xtreme_house", f"{key}_firmware")


@pytest.mark.parametrize("known", [True, False])
async def test_firmware_gets_the_name_without_number(rig, known):
    if not known:
        await rig.ids.async_run()  # Gerät kommt erst später dazu
    device, own = _firmware(rig)
    assert own() == "update.labor_pumpe_firmware_2"
    await rig.ids.async_run()
    await rig.ids.async_run()
    assert own() == "update.labor_pumpe_firmware"
    assert rig.id("xh1l_1_fw", "update") == "update.labor_pumpe_firmware_3"
    rig.dev.async_update_device(device.id, name_by_user="Lüfter")  # folgt weiter dem Namen
    await rig.ids.async_run()
    assert own() == "update.labor_luefter_firmware"


async def test_firmware_name_stays_if_used_renamed_or_enabled(rig, tmp_path):
    await rig.ids.async_run()
    (tmp_path / "packages").mkdir()
    (tmp_path / "packages" / "x.yaml").write_text("e: update.labor_pumpe_firmware_2\n")
    _, used = _firmware(rig)
    await rig.ids.async_run()
    await rig.ids.async_run()
    assert used() == "update.labor_pumpe_firmware_2"
    (tmp_path / "packages" / "x.yaml").unlink()
    rig.ent.async_update_entity(used(), new_entity_id="update.meins")
    again = EntityIds(rig.hass)
    await again.async_run()
    assert used() == "update.meins" and rig.id("xh1l_1_fw", "update") == "update.labor_pumpe_firmware"


async def test_firmware_name_stays_if_the_other_is_enabled(rig):
    await rig.ids.async_run()
    _, own = _firmware(rig, disabled=False)
    await rig.ids.async_run()
    assert own() == "update.labor_pumpe_firmware_2"
