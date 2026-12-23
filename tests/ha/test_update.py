"""Tests mit Home Assistant und nachgebildetem Modul:
pip install pytest-homeassistant-custom-component paho-mqtt && pytest tests/ha
"""

import base64
import hashlib
from unittest.mock import patch

import pytest
from aiohttp import web
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_mqtt_message

from custom_components.xtreme_house import update as upd
from custom_components.xtreme_house.firmware import Release

IMAGE = b"\xe9" + bytes(range(256)) * 1000
NEW = "0.1.99"


class Module:
    """Modul mit Weboberfläche. fails: Antworten auf die nächsten Uploads (Status oder "drop")."""

    def __init__(self, hass, key, version):
        self.hass, self.key, self.version = hass, key, version
        self.fails, self.log, self.password, self.silent = [], [], None, False

    def report(self):
        async_fire_mqtt_message(
            self.hass, f"{self.key}/fw/state",
            f'{{"installed_version":"{self.version}","latest_version":"{self.version}","ip":"192.168.0.97"}}',
        )

    def _denied(self, request):
        want = "Basic " + base64.b64encode(f"admin:{self.password}".encode()).decode()
        return self.password and request.headers.get("Authorization") != want

    async def info(self, request):
        if self._denied(request):
            return web.Response(status=401)
        return web.json_response({"cur": self.version, "latest": "", "st": "idle"})

    async def reboot(self, _request):
        self.log.append("reboot")
        return web.json_response({"ok": True})

    async def upload(self, request):
        fail = self.fails.pop(0) if self.fails else None
        self.log.append(f"upload {fail or 'ok'}")
        if fail == "drop":
            await request.content.read(20000)
            request.transport.abort()
            return web.Response()
        part = await (await request.multipart()).next()
        data = bytes(await part.read())
        if fail:
            return web.json_response({"ok": False}, status=fail)
        assert part.name == "firmware" and data == IMAGE
        assert request.query["md5"] == hashlib.md5(IMAGE).hexdigest()
        if not self.silent:
            self.version = NEW
            self.report()
        return web.json_response({"ok": True})

    async def firmware(self, _request):
        return web.Response(body=IMAGE)


@pytest.fixture
async def setup(hass, mqtt_mock, socket_enabled, aiohttp_server):
    async def _setup(key="xh16io", version="0.1.34", options=None, sha=None, offline=False, state=True):
        module = Module(hass, key, version)
        app = web.Application(client_max_size=2**21)
        app.add_routes([
            web.get("/api/update/info", module.info), web.post("/api/reboot", module.reboot),
            web.post("/api/update", module.upload), web.get("/fw.bin", module.firmware),
        ])
        server = await aiohttp_server(app)
        url = str(server.make_url("")).rstrip("/")
        release = Release(NEW, f"{url}/fw.bin", "https://github.com/x", "Neuigkeiten", sha or hashlib.sha256(IMAGE).hexdigest())

        async def latest(self):
            if offline:
                raise UpdateFailed("offline")
            return release

        mqtt_entry = hass.config_entries.async_entries("mqtt")[0]
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=mqtt_entry.entry_id, identifiers={("mqtt", key)}, manufacturer="xtreme house", name="Modul",
            sw_version=version)
        module.device_id = device.id
        er.async_get(hass).async_get_or_create("update", "mqtt", f"{key}_fw", config_entry=mqtt_entry, device_id=device.id)
        entry = MockConfigEntry(domain="xtreme_house", unique_id=key, title="Modul", data={"key": key}, options=options or {})
        entry.add_to_hass(hass)
        patches = [
            patch.object(upd.ReleaseCoordinator, "_async_update_data", latest),
            patch.object(upd, "_module_url", lambda ip, path: f"{url}{path}"),
            patch.object(upd, "RESTART_DELAY_S", 0), patch.object(upd, "POLL_S", 0.02),
            patch.object(upd, "RESTART_TIMEOUT_S", 0.2), patch.object(upd, "BUSY_TIMEOUT_S", 0.5),
        ]
        for p in patches:
            p.start()
        started.extend(patches)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        if state:
            module.report()
            await hass.async_block_till_done()
        module.entry = entry
        module.entity = er.async_get(hass).async_get_entity_id("update", "xtreme_house", f"{key}_firmware")
        return module

    started = []
    yield _setup
    for p in started:
        p.stop()


async def install(hass, module):
    await hass.services.async_call("update", "install", {"entity_id": module.entity}, blocking=True)
    await hass.async_block_till_done()


async def test_shows_update_on_the_modules_device(hass, setup, caplog):
    m = await setup()
    state = hass.states.get(m.entity)
    assert (state.state, state.attributes["installed_version"], state.attributes["latest_version"]) == ("on", "0.1.34", NEW)
    assert state.attributes["supported_features"] == 21
    assert er.async_get(hass).async_get(m.entity).device_id == m.device_id
    assert "deprecated" not in caplog.text.lower() and "will stop working" not in caplog.text


async def test_install(hass, setup):
    m = await setup()
    seen = []
    hass.bus.async_listen("state_changed", lambda e: seen.append(e.data["new_state"].attributes.get("update_percentage")) if e.data["entity_id"] == m.entity else None)
    await install(hass, m)
    state = hass.states.get(m.entity)
    assert m.log == ["upload ok"]
    assert (state.state, state.attributes["in_progress"], state.attributes["update_percentage"]) == ("off", False, None)
    assert 100 in seen and any(p and 0 < p < 100 for p in seen)


async def test_old_firmware_restarts_first_and_uploads_only_once(hass, setup):
    m = await setup(version="0.1.33")
    await install(hass, m)
    assert m.log == ["reboot", "upload ok"]


@pytest.mark.parametrize("fail", ["drop", 503, 500])
async def test_old_firmware_never_retries(hass, setup, fail):
    m = await setup(version="0.1.33")
    m.fails = [fail]
    with pytest.raises(HomeAssistantError):
        await install(hass, m)
    assert m.log == ["reboot", f"upload {fail}"]
    assert hass.states.get(m.entity).attributes["in_progress"] is False


async def test_busy_module_is_retried(hass, setup):
    m = await setup()
    m.fails = [503, 503]
    await install(hass, m)
    assert m.log == ["upload 503", "upload 503", "upload ok"]


@pytest.mark.parametrize("fail", ["drop", 500])
async def test_failed_upload_can_be_repeated_by_user(hass, setup, fail):
    m = await setup()
    m.fails = [fail]
    with pytest.raises(HomeAssistantError):
        await install(hass, m)
    assert m.log == [f"upload {fail}"]
    await install(hass, m)
    assert hass.states.get(m.entity).state == "off"


async def test_bad_download_never_reaches_module(hass, setup):
    m = await setup(sha="0" * 64)
    with pytest.raises(HomeAssistantError, match="Prüfsumme"):
        await install(hass, m)
    assert m.log == []


async def test_password(hass, setup):
    m = await setup()
    m.password = "geheim"
    with pytest.raises(HomeAssistantError, match="Passwort"):
        await install(hass, m)
    assert m.log == []
    result = await hass.config_entries.options.async_init(m.entry.entry_id)
    assert result["menu_options"] == ["mapping", "add_channel", "remove", "web_password"]
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "web_password"})
    await hass.config_entries.options.async_configure(result["flow_id"], {"web_password": "geheim"})
    await install(hass, m)
    assert m.log == ["upload ok"]


async def test_module_does_not_come_back(hass, setup):
    m = await setup()
    m.silent = True
    with pytest.raises(HomeAssistantError, match="nicht mit Version"):
        await install(hass, m)


async def test_without_ip_only_shows(hass, setup):
    m = await setup("xhdc_1", "0.2.23", state=False)
    state = hass.states.get(m.entity)
    assert state.attributes["installed_version"] == "0.2.23"
    assert not state.attributes["supported_features"] & 1


async def test_github_offline(hass, setup):
    m = await setup(offline=True)
    state = hass.states.get(m.entity)
    assert (state.state, state.attributes["installed_version"], state.attributes["supported_features"]) == ("off", "0.1.34", 0)


async def test_firmware_entity_is_replaced_and_restored(hass, setup):
    m = await setup()
    registry = er.async_get(hass)
    old = registry.async_get_entity_id("update", "mqtt", "xh16io_fw")
    assert registry.async_get(old).disabled_by is er.RegistryEntryDisabler.INTEGRATION
    registry.async_update_entity(old, disabled_by=None)  # Nutzer will sie doch sehen: das bleibt so
    await hass.config_entries.async_reload(m.entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(old).disabled_by is None
    registry.async_update_entity(old, disabled_by=er.RegistryEntryDisabler.INTEGRATION)
    await hass.config_entries.async_remove(m.entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(old).disabled_by is None
    assert dr.async_get(hass).async_get(m.device_id)


async def test_dimmer_is_added_without_mapping(hass, setup):
    await setup()
    mqtt_entry = hass.config_entries.async_entries("mqtt")[0]
    for ident, model in (("xhdc_1", "DC-Dimmer 16 Kanal"), ("xhdc_1_ch01", "DC-Dimmer Kanal")):
        dr.async_get(hass).async_get_or_create(config_entry_id=mqtt_entry.entry_id, identifiers={("mqtt", ident)},
                                               manufacturer="xtreme house", name=ident, model=model, sw_version="0.2.23")
    await hass.async_block_till_done()
    flow = next(f for f in hass.config_entries.flow.async_progress() if f["handler"] == "xtreme_house")
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    entry = result["result"]
    assert er.async_get(hass).async_get_entity_id("update", "xtreme_house", "xhdc_1_firmware")
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    assert menu["menu_options"] == ["web_password"]
