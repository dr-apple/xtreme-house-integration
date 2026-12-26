"""xtreme house 2.5 hat einen Eintrag: Erkennung, Umzug des früheren Eintrags der Eingänge, Zeitplan-Seite."""

import json
from unittest.mock import patch

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util.yaml import load_yaml
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

import custom_components.xtreme_house as xh
from custom_components.xtreme_house import config_flow, panel
from custom_components.xtreme_house.binding import make_binding
from test_schedule import HALF, KEY, OPEN, Device

LAMP = [{"module": "relais16", "channel": 2, "kind": "ch"}]


def _mqtt(hass, entry_main=True):
    mqtt = MockConfigEntry(domain="mqtt")
    mqtt.add_to_hass(hass)
    registry, devices = er.async_get(hass), dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=mqtt.entry_id, identifiers={("mqtt", "xh25_1")}, manufacturer="xtreme house", name="Rollladen")
    for domain, uid in (("cover", "xh25_1_rl01"), ("binary_sensor", "xh25_1_in_ch01"), ("binary_sensor", "xh25_1_in_ch02")):
        registry.async_get_or_create(domain, "mqtt", uid, config_entry=mqtt, device_id=device.id, original_name=uid)
    registry.async_get_or_create("light", "mqtt", "relais16_ch02", config_entry=mqtt, original_name="Lampe")
    return mqtt, device


def _entry(hass, key, title, **options):
    entry = MockConfigEntry(domain="xtreme_house", unique_id=key, title=title, data={"key": key}, options=options)
    entry.add_to_hass(hass)
    return entry


async def test_only_one_discovery(hass):
    _mqtt(hass)
    with patch.object(hass.config_entries.flow, "async_init") as init:
        await xh.async_check_new_modules(hass)
        await hass.async_block_till_done()
    assert [c.kwargs["data"]["key"] for c in init.call_args_list] == ["xh25_1"]


async def test_setup_without_mapping_and_links_by_gear(hass):
    _mqtt(hass)
    flow = config_flow.XtremeHouseConfigFlow()
    flow.hass, flow.context, flow.handler, flow.flow_id = hass, {"source": "discovery"}, "xtreme_house", "x"
    flow._take({"key": "xh25_1", "name": "Rollladen", "channels": 1})
    assert (await flow.async_step_confirm({}))["type"] == "create_entry"
    entry = _entry(hass, "xh25_1", "Rollladen", bindings=[])
    options = config_flow.XtremeHouseOptionsFlow()
    options.hass, options.handler, options.context = hass, entry.entry_id, {}
    assert (await options.async_step_init())["menu_options"][:3] == ["mapping", "add_channel", "remove"]
    form = await options.async_step_mapping()
    assert [str(k) for k in form["data_schema"].schema] == ["c1", "c2"]


async def test_old_input_entry_moves(hass, tmp_path):
    """Verknüpfungen und Automation bleiben, der zweite Eintrag verschwindet."""
    hass.config.config_dir = str(tmp_path)
    _mqtt(hass)
    path = tmp_path / "automations.yaml"
    path.write_text("[]")
    async_mock_service(hass, "automation", "reload")
    bindings = [make_binding(1, "single", "toggle", LAMP), make_binding(2, "single", "on", LAMP)]
    old = _entry(hass, "xh25_1_in", "Rollladen Eingänge", bindings=bindings)
    with patch.object(xh, "input_key", lambda k: k):  # so schrieb es 0.1.52
        await xh.async_sync_automations(hass, [old])
    before, written = path.read_text(), old.options["written"]
    assert len(load_yaml(str(path))) == 1 and written
    main = _entry(hass, "xh25_1", "Rollladen", bindings=[], web_password="geheim")
    with patch.object(hass.config_entries, "async_forward_entry_setups"), patch.object(xh, "async_link_devices"):
        assert await xh.async_setup_entry(hass, old)
        await hass.async_block_till_done()
    assert hass.config_entries.async_entries("xtreme_house") == [main]
    assert dict(main.options) == {"bindings": bindings, "written": written, "web_password": "geheim"}
    await xh.async_sync_automations(hass, [main])
    assert path.read_text() == before


async def test_input_entry_alone_becomes_the_device(hass):
    _mqtt(hass)
    old = _entry(hass, "xh25_1_in", "Rollladen Eingänge", bindings=[1])
    xh._merge_input_entry(hass, old)
    assert (old.unique_id, old.title, old.data["key"], old.options["bindings"]) == ("xh25_1", "Rollladen", "xh25_1", [1])


async def test_link_on_device_page(hass, monkeypatch):
    dev = Device(hass, monkeypatch)
    devices = dr.async_get(hass)
    mqtt = hass.config_entries.async_entries("mqtt")[0]

    def add(ident, **extra):
        return devices.async_get_or_create(
            config_entry_id=mqtt.entry_id, identifiers={("mqtt", ident)}, manufacturer=extra.pop("maker", "xtreme house"), **extra).id

    second, other, foreign = add(f"{KEY}_ch02"), add("xh25_12"), add("xh25_1_x", maker="andere")
    own_link = add(f"{KEY}_ch03", configuration_url="http://192.168.1.5")
    url = lambda i: devices.async_get(i).configuration_url
    panel.async_link_devices(hass)
    panel.async_link_devices(hass)
    assert [url(i) for i in (dev.device.id, second, other, foreign, own_link)] == [
        f"homeassistant://xtreme-house/{KEY}", f"homeassistant://xtreme-house/{KEY}", None, None, "http://192.168.1.5"]
    panel.async_link_devices(hass, removed=KEY)
    assert url(dev.device.id) is None and url(own_link) == "http://192.168.1.5"


@pytest.fixture
async def page(hass, monkeypatch, hass_ws_client):
    dev = Device(hass, monkeypatch)
    await panel.async_setup_panel(hass)
    return dev, await hass_ws_client(hass)


async def _call(client, kind, **data):
    await client.send_json_auto_id({"type": f"xtreme_house/plan/{kind}", **data})
    while (msg := await client.receive_json())["type"] == "event":
        pass
    return msg


async def test_page_reads_and_writes(hass, page):
    dev, client = page
    assert (await _call(client, "list"))["result"] == [{"key": KEY, "name": "Rollladen"}]
    assert (await _call(client, "subscribe", key=KEY))["success"]
    for _ in range(5):  # Stand und die Nachrichten des Geräts
        event = (await client.receive_json())["event"]
        if event["plan"] and event["info"] and event["online"] and event["ip"]:
            break
    assert event["plan"] == {"on": True, "slots": [OPEN, HALF]} and event["name"] == "Rollladen"
    assert event["ip"] == "192.168.0.9"
    assert event["switch"] == "switch.rollladen" and event["device_id"] == dev.device.id
    assert (await _call(client, "set", key=KEY, on=False))["success"]
    assert dev.plan == {"on": False, "slots": [OPEN, HALF]}
    assert (await _call(client, "set", key=KEY, slots=[HALF], base=[OPEN, HALF]))["success"]
    assert dev.plan["slots"] == [HALF]
    count = len(dev.sent)
    assert (await _call(client, "set", key=KEY, slots=[OPEN], base=[OPEN, HALF]))["error"]["code"] == "changed"
    for bad in ([{**OPEN, "a": "on"}], [{}], [{**OPEN, "d": "x"}]):
        assert (await _call(client, "set", key=KEY, slots=bad))["error"]["code"] == "invalid_format"
    dev.online = False
    assert "offline" in (await _call(client, "set", key=KEY, on=True))["error"]["message"]
    assert len(dev.sent) == count
    for kind in ("subscribe", "set"):
        assert not (await _call(client, kind, key="xh25_fremd"))["success"]
    await client.close()
    await hass.async_block_till_done()
    assert not dev.subs


async def test_page_needs_permission(hass, page, hass_admin_user):
    dev, client = page
    hass_admin_user.groups = []
    hass_admin_user.mock_policy({})
    assert (await _call(client, "list"))["result"] == []
    assert not (await _call(client, "subscribe", key=KEY))["success"]
    assert (await _call(client, "set", key=KEY, on=False))["error"]["code"] == "unauthorized"
    assert dev.plan["on"]
