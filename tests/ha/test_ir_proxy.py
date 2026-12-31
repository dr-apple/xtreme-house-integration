"""IR-Proxy: Umrechnung der Zeiten und die beiden Entitäten."""

import pytest

pytest.importorskip("homeassistant.components.infrared")

from homeassistant.components import infrared
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import async_fire_mqtt_message

from custom_components.xtreme_house.infrared import decode, encode


def test_format():
    assert encode([9000, -4500, 560, -560], 38000) == bytes([38, 0, 0x28, 0x23, 0x94, 0x11, 0x30, 2, 0x30, 2])
    assert encode([-5, 100, 100, -70000], 0)[2:] == bytes([200, 0, 0xFF, 0xFF])
    assert decode(encode([9000, -4500, 560], 36000)).timings == [9000, -4500, 560]
    assert decode(b"\x26\x00") is None and decode(b"\x26\x00\x01") is None
    with pytest.raises(HomeAssistantError):
        encode([], 38000)
    with pytest.raises(HomeAssistantError):
        encode([1, -1] * 401, 38000)


class _Command(infrared.InfraredCommand):
    def __init__(self):
        super().__init__(modulation=38000)

    def get_raw_timings(self):
        return [9000, -4500, 560]


async def test_entities(hass, mqtt_mock):
    from homeassistant.helpers import device_registry as dr
    from homeassistant.helpers import entity_registry as er
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    mqtt_entry = hass.config_entries.async_entries("mqtt")[0]
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=mqtt_entry.entry_id, identifiers={("mqtt", "xhir_1")}, name="IR Bridge", manufacturer="xtreme house", model="IR Bridge")
    entry = MockConfigEntry(domain="xtreme_house", unique_id="xhir_1", title="IR Bridge")
    entry.add_to_hass(hass)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("custom_components.xtreme_house.update.repo_for", lambda key: None)  # ohne GitHub
        assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert not infrared.async_get_emitters(hass)  # alte Firmware: keine Entitäten

    async_fire_mqtt_message(hass, "xhir_1/ir/proxy", "1")
    await hass.async_block_till_done()
    async_fire_mqtt_message(hass, "xhir_1/availability", "online")
    await hass.async_block_till_done()
    emitter, receiver = infrared.async_get_emitters(hass)[0], infrared.async_get_receivers(hass)[0]
    registry = er.async_get(hass)
    assert hass.states.get(emitter).state != "unavailable"
    assert hass.states.get(receiver).state != "unavailable"
    assert registry.async_get(emitter).device_id == registry.async_get(receiver).device_id == device.id

    await infrared.async_send_command(hass, emitter, _Command())
    assert mqtt_mock.async_publish.call_args.args[:2] == ("xhir_1/ir/send", encode([9000, -4500, 560], 38000))

    got = []
    infrared.async_subscribe_receiver(hass, receiver, got.append)
    async_fire_mqtt_message(hass, "xhir_1/ir/rx", bytes([38, 0, 0x28, 0x23, 0x94, 0x11]))
    await hass.async_block_till_done()
    assert got[0].timings == [9000, -4500]
