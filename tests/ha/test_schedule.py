"""Zeitplan über Dialog und Dienst, mit nachgebildetem Gerät."""

import json
from unittest.mock import patch

import pytest
import voluptuous as vol
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

import custom_components.xtreme_house as xh
from custom_components.xtreme_house import config_flow, plan_mqtt
from custom_components.xtreme_house.plan import parse_plan

KEY = "xh25_1"
OPEN = {"on": True, "d": 31, "t": "06:45", "c": 1, "a": "open"}
HALF = {"on": True, "d": 96, "t": "08:00", "c": 1, "a": "pos", "v": 50}


class Device:
    """Meldet Plan, Möglichkeiten und Erreichbarkeit wie die Firmware und nimmt neue Pläne an."""

    def __init__(self, hass, monkeypatch):
        self.hass, self.subs, self.sent = hass, [], []
        self.plan, self.online, self.answers, self.has = {"on": True, "slots": [OPEN, HALF]}, True, True, True
        self.info = {"max": 3, "ch": [{"c": 1, "n": "Rollladen", "a": ["open", "close", "pos"]}]}
        registry = er.async_get(hass)
        mqtt_entry = MockConfigEntry(domain="mqtt")
        mqtt_entry.add_to_hass(hass)
        self.device = dr.async_get(hass).async_get_or_create(
            config_entry_id=mqtt_entry.entry_id, identifiers={("mqtt", KEY)}, manufacturer="xtreme house", name="Rollladen")
        registry.async_get_or_create("switch", "mqtt", f"{KEY}_plan", config_entry=mqtt_entry, device_id=self.device.id)
        self.entry = MockConfigEntry(domain="xtreme_house", unique_id=KEY, title="2.5", options={"bindings": [], "extra": 1})
        self.entry.add_to_hass(hass)

        async def ready(_hass):
            return True

        monkeypatch.setattr(plan_mqtt.mqtt, "async_wait_for_mqtt_client", ready)
        monkeypatch.setattr(plan_mqtt.mqtt, "async_subscribe", self.subscribe)
        monkeypatch.setattr(plan_mqtt.mqtt, "async_publish", self.publish)
        monkeypatch.setattr(plan_mqtt, "READ_S", 0.05)
        monkeypatch.setattr(plan_mqtt, "WRITE_S", 0.05)

    def _payload(self, topic):
        return {"plan/state": json.dumps(self.plan), "plan/info": json.dumps(self.info),
                "availability": "online" if self.online else "offline",
                "fw/state": '{"installed_version":"0.1.9","ip":"192.168.0.9"}'}[topic]

    def report(self, topic, action=None):
        msg = type("Msg", (), {"topic": f"{KEY}/{topic}", "payload": self._payload(topic)})()
        for sub_topic, sub_action in list(self.subs):
            if sub_topic == topic and (action is None or sub_action is action):
                self.hass.loop.call_soon(sub_action, msg)

    async def subscribe(self, _hass, topic, action):
        item = (topic.removeprefix(f"{KEY}/"), action)
        self.subs.append(item)
        if self.has:
            self.report(item[0], action)
        return callback(lambda: self.subs.remove(item))

    async def publish(self, _hass, topic, payload):
        self.sent.append((topic, payload))
        if self.answers:
            assert topic == f"{KEY}/plan/set"
            self.plan = parse_plan(payload)
            self.report("plan/state")


@pytest.fixture
def dev(hass, monkeypatch):
    return Device(hass, monkeypatch)


async def _flow(hass, dev):
    flow = config_flow.XtremeHouseOptionsFlow()
    flow.hass, flow.handler, flow.flow_id = hass, dev.entry.entry_id, "x"
    flow.context = {}
    return flow


def _form(**changes):
    return {"days": ["0", "1"], "time": "09:30:00", "target": "1|close", "position": 20, "enabled": True, **changes}


async def test_dialog_add_edit_delete(hass, dev):
    flow = await _flow(hass, dev)
    assert (await flow.async_step_init())["menu_options"][0] == "schedule"
    shown = await flow.async_step_schedule()
    assert "Mo–Fr 06:45 · Rollladen: Auf" in shown["description_placeholders"]["plan"]
    form = await flow.async_step_schedule({"slot": "new"})
    assert form["step_id"] == "schedule_slot" and "delete" not in form["data_schema"].schema
    done = await flow.async_step_schedule_slot(_form())
    new = {"on": True, "d": 3, "t": "09:30", "c": 1, "a": "close"}
    assert done["step_id"] == "schedule" and dev.plan["slots"] == [OPEN, HALF, new]
    # voll: keine neue Schaltzeit mehr angeboten
    options = done["data_schema"].schema["slot"].config["options"]
    assert [o["value"] for o in options] == ["0", "1", "2", "done"]
    # ändern
    form = await flow.async_step_schedule({"slot": "1"})
    values = form["data_schema"]({})
    assert (values["days"], values["time"], values["target"], values["delete"]) == (["5", "6"], "08:00:00", "1|pos", False)
    await flow.async_step_schedule_slot(_form(target="1|pos", days=["6"], enabled=False, delete=False))
    assert dev.plan["slots"][1:] == [new, {"on": False, "d": 64, "t": "09:30", "c": 1, "a": "pos", "v": 20}]
    # löschen
    await flow.async_step_schedule({"slot": "0"})
    await flow.async_step_schedule_slot(_form(delete=True))
    assert OPEN not in dev.plan["slots"] and len(dev.plan["slots"]) == 2
    end = await flow.async_step_schedule({"slot": "done"})
    assert end["type"] == "create_entry" and end["data"] == {"bindings": [], "extra": 1}
    assert not dev.subs  # keine Abos übrig


async def test_dialog_errors(hass, dev):
    flow = await _flow(hass, dev)
    await flow.async_step_schedule()
    await flow.async_step_schedule({"slot": "new"})
    for form in (_form(days=[]), _form(target="1|pos", position=None)):
        result = await flow.async_step_schedule_slot(form)
        assert result["errors"] == {"base": "schedule_invalid"} and result["description_placeholders"]["error"]
    dev.answers = False
    assert "bestätigt" in (await flow.async_step_schedule_slot(_form()))["description_placeholders"]["error"]
    dev.online, before = False, len(dev.sent)
    assert "offline" in (await flow.async_step_schedule_slot(_form()))["description_placeholders"]["error"]
    assert len(dev.sent) == before
    dev.has = False
    for step in (flow.async_step_schedule, flow.async_step_schedule_slot):
        assert (await step())["reason"] == "schedule_failed"
    assert (await flow.async_step_schedule_slot(_form()))["reason"] == "schedule_failed"
    assert not dev.subs


async def test_changed_on_device_meanwhile(hass, dev):
    flow = await _flow(hass, dev)
    await flow.async_step_schedule()
    await flow.async_step_schedule({"slot": "0"})
    dev.plan = {"on": True, "slots": [HALF]}
    result = await flow.async_step_schedule_slot(_form(delete=False))
    assert result["step_id"] == "schedule" and not dev.sent


async def test_service(hass, dev):
    with patch.object(xh, "EntityIds"):
        assert await xh.async_setup(hass, {})

    async def call(name, **data):
        return await hass.services.async_call(
            "xtreme_house", name, {"device_id": dev.device.id, **data}, blocking=True, return_response=name == "get_schedule")

    got = await call("get_schedule")
    assert got["enabled"] and got["slots"][1] == {
        "days": ["sat", "sun"], "time": "08:00", "channel": 1, "action": "pos", "enabled": True, "position": 50}
    await call("set_schedule", enabled=False)
    assert dev.plan == {"on": False, "slots": [OPEN, HALF]}
    await call("set_schedule", slots=[{"time": 750, "action": "close"}, {"days": "mon", "time": "07:05", "action": "open"}])
    assert dev.plan == {"on": False, "slots": [
        {"on": True, "d": 1, "t": "07:05", "c": 1, "a": "open"}, {"on": True, "d": 127, "t": "12:30", "c": 1, "a": "close"}]}
    await call("set_schedule", **{k: v for k, v in (await call("get_schedule")).items()})
    count = len(dev.sent)
    await call("set_schedule", enabled=False)  # nichts zu ändern
    assert len(dev.sent) == count
    with pytest.raises(ServiceValidationError, match="kann"):
        await call("set_schedule", slots=[{"time": "07:00", "action": "on"}])
    for bad in ({"time": "25:00", "action": "open"}, {"time": "07:00", "action": "x"}, {"time": "07:00", "action": "open", "days": []}):
        with pytest.raises(vol.Invalid):
            await call("set_schedule", slots=[bad])
    dev.online = False
    with pytest.raises(HomeAssistantError, match="offline"):
        await call("set_schedule", enabled=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("xtreme_house", "set_schedule", {"device_id": "gibtsnicht"}, blocking=True)
