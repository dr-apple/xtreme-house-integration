"""xtreme house 2.5: Rollladen und Eingänge in einem Gerät, bei 2 Relais in zwei Geräten."""

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.xtreme_house import _device_name
from custom_components.xtreme_house.discovery import async_find_modules


def _add(hass, entry, ident, name, entities, via=None):
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("mqtt", ident)}, name=name, manufacturer="xtreme house",
        model="2.5 Relais und Rollladen",
    )
    registry = er.async_get(hass)
    return [
        registry.async_get_or_create(
            domain, "mqtt", uid, config_entry=entry, device_id=device.id, original_name=original
        ).entity_id
        for domain, uid, original in entities
    ]


def _inputs(num):
    uid = f"xh25_1_in_ch0{num}"
    return [
        ("select", f"{uid}_art", f"Eingang {num} Eingangsart"), ("event", f"{uid}_single", f"Eingang {num} Einzel"),
        ("binary_sensor", uid, f"Eingang {num}"),
    ]


def _summary(hass):
    return [(m.key, m.name, [(c.number, c.name, c.kind) for c in m.channels]) for m in async_find_modules(hass)]


async def test_cover_is_one_device(hass):
    entry = MockConfigEntry(domain="mqtt")
    entry.add_to_hass(hass)
    ids = _add(hass, entry, "xh25_1", "Rollladen drei", [
        ("sensor", "xh25_1_rl01_power", "Leistung"), ("number", "xh25_1_in_hold", "Taster Haltezeit"),
        *_inputs(1), *_inputs(2), ("cover", "xh25_1_rl01", None),
    ])
    assert _summary(hass) == [
        ("xh25_1", "Rollladen drei", [(1, "Rollladen drei", "rl")]),
        ("xh25_1_in", "Rollladen drei Eingänge", [(1, "Eingang 1", "ch"), (2, "Eingang 2", "ch")]),
    ]
    assert _device_name(hass, ids[3]) == "Eingang 1"
    assert _device_name(hass, ids[-1]) == "Rollladen drei"


async def test_two_relays_are_two_devices(hass):
    entry = MockConfigEntry(domain="mqtt")
    entry.add_to_hass(hass)
    _add(hass, entry, "xh25_1", "Licht Flur", [
        ("sensor", "xh25_1_ch01_power", "Leistung"), ("switch", "xh25_1_ch01", None), *_inputs(1)])
    _add(hass, entry, "xh25_1_ch02", "Licht Bad", [
        ("sensor", "xh25_1_ch02_power", "Leistung"), ("light", "xh25_1_ch02", None), *_inputs(2)])
    assert _summary(hass) == [
        ("xh25_1", "Licht Flur", [(1, "Licht Flur", "ch"), (2, "Licht Bad", "ch")]),
        ("xh25_1_in", "Licht Flur Eingänge", [(1, "Eingang 1", "ch"), (2, "Eingang 2", "ch")]),
    ]


async def test_1l_is_one_device(hass):
    """xtreme house 1L: ein Relais, beide Eingänge im selben Gerät."""
    entry = MockConfigEntry(domain="mqtt")
    entry.add_to_hass(hass)
    _add(hass, entry, "xh1l_1", "Licht Flur", [
        ("sensor", "xh1l_1_temp", "Temperatur"), ("number", "xh1l_1_in_hold", "Taster Haltezeit"), ("light", "xh1l_1_ch01", None),
        ("binary_sensor", "xh1l_1_in_ch01", "Eingang 1"), ("binary_sensor", "xh1l_1_in_ch02", "Eingang 2"),
    ])
    assert _summary(hass) == [
        ("xh1l_1", "Licht Flur", [(1, "Licht Flur", "ch")]),
        ("xh1l_1_in", "Licht Flur Eingänge", [(1, "Eingang 1", "ch"), (2, "Eingang 2", "ch")]),
    ]


async def test_plug_with_button_and_bluetooth(hass):
    """iPlug S60: ein Gerät, das sich über die MAC auch die ESPHome-Integration (Bluetooth-Proxy) teilt.

    Der Proxy hat dort ein eigenes Gerät und darf nicht als zweites Modul erscheinen.
    """
    esphome = MockConfigEntry(domain="esphome")
    esphome.add_to_hass(hass)
    mac = {("mac", "3c:dc:75:00:00:01")}
    registry = dr.async_get(hass)
    registry.async_get_or_create(
        config_entry_id=esphome.entry_id, connections=mac, name="iPlug S60 Bluetooth", manufacturer="xtreme house", model="iPlug S60")
    entry = MockConfigEntry(domain="mqtt")
    entry.add_to_hass(hass)
    registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("mqtt", "xhs60_1")}, connections=mac, name="iPlug S60",
        manufacturer="xtreme house", model="iPlug S60")
    ids = _add(hass, entry, "xhs60_1", "iPlug S60", [
        ("switch", "xhs60_1_ch01", None), ("sensor", "xhs60_1_ch01_power", "Leistung"),
        ("event", "xhs60_1_in_ch01_double", "Taster Doppel"), ("binary_sensor", "xhs60_1_in_ch01", "Taster"),
        ("switch", "xhs60_1_in_ch01_link", "Taster Gekoppelt")])
    # Der eingebaute Taster ist kein eigenes Modul
    assert _summary(hass) == [("xhs60_1", "iPlug S60", [(1, "iPlug S60", "ch")])]
    assert _device_name(hass, ids[2]) == "Taster"
