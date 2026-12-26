"""Zeitplan-Seite in Home Assistant: Seite anmelden, Button „Besuchen“ an den Geräten, Daten für die Seite."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.components import mqtt, websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.loader import async_get_integration

from .const import DOMAIN
from .discovery import async_module_device
from .firmware import parse_state
from .grouping import MANUFACTURER
from .plan import check_slots, parse_info, parse_plan
from .plan_mqtt import PlanLink, has_plan

PANEL_PATH = "xtreme-house"
STATIC_PATH = f"/{DOMAIN}_static"
_LINK = f"homeassistant://{PANEL_PATH}/"


async def async_setup_panel(hass: HomeAssistant) -> None:
    """Seite und ihre Befehle anmelden. In der Seitenleiste erscheint sie nicht, der Weg führt über das Gerät."""
    for command in (ws_list, ws_subscribe, ws_set):
        websocket_api.async_register_command(hass, command)
    if "frontend" not in hass.config.components:
        return
    from homeassistant.components import panel_custom
    from homeassistant.components.http import StaticPathConfig

    version = (await async_get_integration(hass, DOMAIN)).version
    folder = Path(__file__).parent
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(f"{STATIC_PATH}/panel.js", str(folder / "frontend" / "panel.js"), True),
            StaticPathConfig(f"{STATIC_PATH}/icon.png", str(folder / "brand" / "icon.png"), True),
        ]
    )
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_PATH,
        webcomponent_name="xtreme-house-panel",
        module_url=f"{STATIC_PATH}/panel.js?v={version}",
    )


@callback
def async_link_devices(hass: HomeAssistant, removed: str | None = None) -> None:
    """Button „Besuchen“ an allen Geräten eingerichteter Module mit Zeitschaltuhr. Fremde Links bleiben."""
    registry = dr.async_get(hass)
    keys = {
        e.unique_id
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.unique_id and e.unique_id != removed and has_plan(hass, e.unique_id)
    }
    for item in list(registry.devices):
        device = registry.async_get(item) if isinstance(item, str) else item
        if device is None or device.manufacturer != MANUFACTURER:
            continue
        current = device.configuration_url
        if current and not current.startswith(_LINK):
            continue
        idents = [ident for domain, ident in device.identifiers if domain == "mqtt"]
        key = next((k for k in keys for i in idents if i == k or i.startswith(f"{k}_")), None)
        wanted = f"{_LINK}{key}" if key else None
        if wanted != current:
            registry.async_update_device(device.id, configuration_url=wanted)


def _switch(hass: HomeAssistant, key: str) -> str | None:
    return er.async_get(hass).async_get_entity_id("switch", "mqtt", f"{key}_plan")


def _allowed(hass: HomeAssistant, connection: websocket_api.ActiveConnection, key: str) -> bool:
    """Den Plan darf sehen und ändern, wer auch den Schalter „Zeitschaltuhr“ bedienen darf."""
    entity_id = _switch(hass, key)
    known = any(e.unique_id == key for e in hass.config_entries.async_entries(DOMAIN))
    return bool(known and entity_id and connection.user.permissions.check_entity(entity_id, POLICY_CONTROL))


def _name(hass: HomeAssistant, key: str) -> str:
    device = async_module_device(hass, key)
    return (device.name_by_user or device.name or key) if device else key


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/plan/list"})
@callback
def ws_list(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Alle Module mit Zeitschaltuhr."""
    keys = [e.unique_id for e in hass.config_entries.async_entries(DOMAIN) if e.unique_id]
    modules = [{"key": k, "name": _name(hass, k)} for k in keys if _allowed(hass, connection, k)]
    connection.send_result(msg["id"], sorted(modules, key=lambda m: m["name"].lower()))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/plan/subscribe", vol.Required("key"): str})
@websocket_api.async_response
async def ws_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Plan eines Moduls laufend melden, solange die Seite offen ist."""
    key = msg["key"]
    if not _allowed(hass, connection, key):
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Kein Modul mit Zeitschaltuhr")
        return
    state: dict[str, Any] = {"plan": None, "info": None, "online": None, "ip": None}

    @callback
    def _send() -> None:
        registry = er.async_get(hass)
        device = async_module_device(hass, key)
        connection.send_event(
            msg["id"],
            {
                **state,
                "name": _name(hass, key),
                "device_id": device.id if device else None,
                "switch": _switch(hass, key),
                "next": registry.async_get_entity_id("sensor", "mqtt", f"{key}_plan_next"),
            },
        )

    @callback
    def _on_message(message) -> None:
        topic = message.topic.removeprefix(f"{key}/")
        if topic == "plan/state":
            new = {"plan": parse_plan(message.payload) or state["plan"]}
        elif topic == "plan/info":
            new = {"info": parse_info(message.payload) or state["info"]}
        elif topic == "availability":
            new = {"online": message.payload == "online"}
        else:
            new = {"ip": parse_state(message.payload).get("ip") or state["ip"]}
        if any(state[k] != v for k, v in new.items()):
            state.update(new)
            _send()

    unsubs: list = []

    @callback
    def _stop() -> None:
        while unsubs:
            unsubs.pop()()

    try:
        for topic in ("plan/info", "plan/state", "availability", "fw/state"):
            unsubs.append(await mqtt.async_subscribe(hass, f"{key}/{topic}", _on_message))
    except HomeAssistantError as err:
        _stop()
        connection.send_error(msg["id"], websocket_api.ERR_HOME_ASSISTANT_ERROR, str(err))
        return
    connection.subscriptions[msg["id"]] = _stop
    connection.send_result(msg["id"])
    _send()


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/plan/set",
        vol.Required("key"): str,
        vol.Optional("on"): bool,
        vol.Optional("slots"): [dict],
        # Stand, von dem die Seite ausgegangen ist
        vol.Optional("base"): [dict],
    }
)
@websocket_api.async_response
async def ws_set(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Plan speichern oder pausieren. Antwortet erst, wenn das Gerät bestätigt hat."""
    if not _allowed(hass, connection, msg["key"]):
        raise Unauthorized
    try:
        async with PlanLink(hass, msg["key"]) as link:
            plan = {"on": msg.get("on", link.plan["on"]), "slots": link.plan["slots"]}
            if "slots" in msg:
                if "base" in msg and msg["base"] != link.plan["slots"]:
                    connection.send_error(msg["id"], "changed", "Der Zeitplan wurde inzwischen am Gerät geändert")
                    return
                try:
                    plan["slots"] = check_slots(msg["slots"], link.info)
                except (ValueError, KeyError, TypeError) as err:
                    connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
                    return
            await link.write(plan)
    except HomeAssistantError as err:
        connection.send_error(msg["id"], websocket_api.ERR_HOME_ASSISTANT_ERROR, str(err))
        return
    connection.send_result(msg["id"])
