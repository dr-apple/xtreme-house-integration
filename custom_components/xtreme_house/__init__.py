"""xtreme house: Module finden, neue Module melden und Taster mit Ausgängen verknüpfen."""

from __future__ import annotations

import asyncio
from importlib.util import find_spec
import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .automations import module_automation_id, plan_module_automation
from .binding import (
    COVER_HALF_POS,
    COVER_HOLD_TIMEOUT_S,
    COVER_POS_STEP,
    DIM_ACTIONS,
    HOLD_ACTIONS,
    DIM_HALF_PCT,
    DIM_STEP_PCT,
    branch_conditions,
    event_trigger,
    hold_dim,
    hold_start,
    join_holds,
    kombi_trigger,
    make_binding,
    multi_channels,
    trigger_id_for,
    unique_id_for,
)
from .const import DOMAIN, SOURCE_DISCOVERY, SYNC_LOCK
from .discovery import async_find_modules
from .entity_ids import EntityIds
from .firmware import input_key, is_input_part, is_ir
from .grouping import MANUFACTURER, channel_name
from .plan import ACTION_NAMES, DAYS, check_slots, from_service, to_service
from .panel import async_link_devices, async_setup_panel
from .plan_mqtt import PlanLink, has_plan

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["update"]
# IR-Proxy (Sender und Empfänger) erst ab Home Assistant 2026.6
if find_spec("homeassistant.components.infrared") and find_spec("infrared_protocols"):
    PLATFORMS.append("infrared")

# Testaufbau: Eingangsmodul, Relais-Modul und Dimmer-Modul (Kennungen aus der Entitätsregistrierung)
TEST_INPUT_UID = "xh16io"
TEST_RELAY_UID = "relais16-16-channel-relai"
TEST_DIMMER_UID = "xhdc_60019466e2bf"

# Plattformen, auf denen Kanal-Geräte der Relais-Firmware als Entität liegen können
_CHANNEL_DOMAINS = ("switch", "light", "fan", "siren", "valve", "lock")


def _time_text(value: object) -> str:
    """Uhrzeit als HH:MM. YAML liest 06:45 ohne Anführungszeichen als Text, 12:30 aber als Zahl (Minuten)."""
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 1440:
        return f"{value // 60:02d}:{value % 60:02d}"
    return cv.time(value).strftime("%H:%M")


SET_SCHEDULE = vol.Schema(
    {
        vol.Required("device_id"): cv.string,
        vol.Optional("enabled"): cv.boolean,
        vol.Optional("slots"): [
            {
                vol.Optional("days"): vol.All(cv.ensure_list, vol.Length(min=1), [vol.In(DAYS)]),
                vol.Required("time"): _time_text,
                vol.Optional("channel", default=1): cv.positive_int,
                vol.Required("action"): vol.In(list(ACTION_NAMES)),
                vol.Optional("position"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
                vol.Optional("enabled", default=True): cv.boolean,
            }
        ],
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Domain einrichten: Änderungen an Geräten beobachten."""
    hass.data.setdefault(DOMAIN, {"asked": set()})

    @callback
    def _devices_changed(_event: Event) -> None:
        async_link_devices(hass)
        hass.async_create_task(async_check_new_modules(hass))

    @callback
    def _started(_event: Event) -> None:
        async_link_devices(hass)
        hass.async_create_task(async_check_new_modules(hass))

    hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, _devices_changed)
    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _started)

    @callback
    def _entity_added(event: Event) -> None:
        # Die Zeitschaltuhr kommt mit einem Firmware-Update dazu
        if event.data["action"] == "create":
            async_link_devices(hass)

    hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, _entity_added)
    await async_setup_panel(hass)

    async def _sync_service(_call: ServiceCall) -> None:
        """Automationen nur auf ausdrücklichen Aufruf neu schreiben (überschreibt Änderungen!)."""
        await async_sync_automations(hass, [e for e in hass.config_entries.async_entries(DOMAIN) if e.unique_id])

    hass.services.async_register(DOMAIN, "sync_automations", _sync_service)

    async def _test_service(_call: ServiceCall) -> None:
        """Testbelegung in die Verknüpfungen des Eingangsmoduls schreiben und die Automation neu bauen."""
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.unique_id == TEST_INPUT_UID:
                # force: die Testbelegung ersetzt die Automation vollständig
                hass.config_entries.async_update_entry(
                    entry, options={**entry.options, "bindings": _test_bindings()}
                )
                await async_sync_automations(hass, [entry], force=True)

    hass.services.async_register(DOMAIN, "test_belegung", _test_service)

    entity_ids = EntityIds(hass)
    entity_ids.async_start()

    async def _rename_service(call: ServiceCall) -> ServiceResponse:
        """Vorhandene Entity-IDs angleichen, ohne apply nur anzeigen."""
        return await entity_ids.async_all(call.data["apply"])

    hass.services.async_register(
        DOMAIN,
        "rename_entities",
        _rename_service,
        schema=vol.Schema({vol.Optional("apply", default=False): bool}),
        supports_response=SupportsResponse.OPTIONAL,
    )

    async def _get_schedule(call: ServiceCall) -> ServiceResponse:
        async with PlanLink(hass, _plan_key(hass, call.data["device_id"])) as link:
            return {"enabled": link.plan["on"], "slots": [to_service(s) for s in link.plan["slots"]]}

    async def _set_schedule(call: ServiceCall) -> None:
        """Zeitplan ersetzen und/oder pausieren. Was nicht angegeben ist, bleibt."""
        async with PlanLink(hass, _plan_key(hass, call.data["device_id"])) as link:
            plan = dict(link.plan)
            plan["on"] = call.data.get("enabled", plan["on"])
            if "slots" in call.data:
                try:
                    plan["slots"] = check_slots([from_service(s) for s in call.data["slots"]], link.info)
                except ValueError as err:
                    raise ServiceValidationError(str(err)) from err
            await link.write(plan)

    hass.services.async_register(
        DOMAIN,
        "get_schedule",
        _get_schedule,
        schema=vol.Schema({vol.Required("device_id"): cv.string}),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(DOMAIN, "set_schedule", _set_schedule, schema=SET_SCHEDULE)
    return True


def _plan_key(hass: HomeAssistant, device_id: str) -> str:
    """Kennung des Moduls, zu dem ein Gerät gehört. Auch das Gerät eines einzelnen Kanals zählt."""
    device = dr.async_get(hass).async_get(device_id)
    if device and device.manufacturer == MANUFACTURER:
        idents = [ident for domain, ident in device.identifiers if domain == "mqtt"]
        for key in [k for i in idents for k in (i, i.rpartition("_")[0])]:
            if key and has_plan(hass, key):
                return key
    raise ServiceValidationError("Dieses Gerät hat keine Zeitschaltuhr")


async def async_check_new_modules(hass: HomeAssistant) -> None:
    """Startet je neuem, noch nicht eingerichtetem Modul einen Hinweis (Discovery-Flow)."""
    store = hass.data.setdefault(DOMAIN, {"asked": set()})
    configured = {entry.unique_id for entry in hass.config_entries.async_entries(DOMAIN)}
    for module in async_find_modules(hass):
        if module.key in configured or module.key in store["asked"] or is_input_part(module.key):
            continue
        store["asked"].add(module.key)
        hass.async_create_task(
            hass.config_entries.flow.async_init(
                DOMAIN,
                context={"source": SOURCE_DISCOVERY},
                data={"key": module.key, "name": module.name, "channels": len(module.channels)},
            )
        )


def _entity_for(hass: HomeAssistant, module: str, channel: int, kind: str) -> str | None:
    """Entity eines Kanals über seine eindeutige Kennung finden (bleibt bei Umbenennung gleich)."""
    registry = er.async_get(hass)
    uid = unique_id_for(module, channel, kind)
    if kind == "ent":
        return module if module and module.count(".") == 1 else None
    if kind == "rl":
        return registry.async_get_entity_id("cover", "mqtt", uid)
    if kind == "ir":
        return registry.async_get_entity_id("button", "mqtt", f"{uid}_send")
    for domain in _CHANNEL_DOMAINS:
        entity_id = registry.async_get_entity_id(domain, "mqtt", uid)
        if entity_id:
            return entity_id
    return None


# Dienst je Domäne und Aktion. Jede Domäne bekommt ihren eigenen Dienst, z. B. light.toggle.
_SERVICES_BY_DOMAIN: dict[str, dict[str, str]] = {
    "switch": {"toggle": "toggle", "on": "turn_on", "off": "turn_off"},
    "light": {"toggle": "toggle", "on": "turn_on", "off": "turn_off"},
    "fan": {"toggle": "toggle", "on": "turn_on", "off": "turn_off"},
    "siren": {"toggle": "toggle", "on": "turn_on", "off": "turn_off"},
    # Summer und Tür: Tastendruck entsperrt (Impuls macht die Relais-Firmware)
    "lock": {"toggle": "unlock", "on": "unlock", "off": "lock"},
    "valve": {"toggle": "toggle", "on": "open_valve", "off": "close_valve"},
    "button": {"toggle": "press"},
    "cover": {"toggle": "toggle", "open": "open_cover", "close": "close_cover", "stop": "stop_cover"},
}
# Fallback für Domänen ohne eigene Dienstliste
_FALLBACK_SERVICES = {"toggle": "toggle", "on": "turn_on", "off": "turn_off"}


def _call_for(entity_id: str, action: str) -> tuple[str, str, dict] | None:
    """Dienst der Domäne der Entität für eine Aktion."""
    domain = entity_id.split(".", 1)[0]
    if domain in _SERVICES_BY_DOMAIN:
        services = _SERVICES_BY_DOMAIN[domain]
    else:
        domain, services = "homeassistant", _FALLBACK_SERVICES
    if action not in services:
        return None
    return (domain, services[action], {"entity_id": entity_id})


def _step_template(entity_id: str) -> str:
    """Helligkeit in Prozent: aus -> Startwert; ab 50 % ein Schritt runter (min. 10 %), darunter einer hoch (max. 100 %)."""
    pct = f"(state_attr('{entity_id}', 'brightness') | int(0)) * 100 / 255"
    return (
        f"{{{{ {DIM_STEP_PCT} if is_state('{entity_id}', 'off') else "
        f"([({pct} - {DIM_STEP_PCT}) | round(0) | int, {DIM_STEP_PCT}] | max if {pct} >= {DIM_HALF_PCT} "
        f"else [({pct} + {DIM_STEP_PCT}) | round(0) | int, 100] | min) }}}}"
    )


def _cover_step_template(entity_id: str) -> str:
    """Rollladen-Position: ab 50 % ein Schritt zu (min. 0 %), darunter einer auf (max. 100 %)."""
    pos = f"(state_attr('{entity_id}', 'current_position') | int(0))"
    return (
        f"{{% set p = {pos} %}}{{{{ [p - {COVER_POS_STEP}, 0] | max if p >= {COVER_HALF_POS} "
        f"else [p + {COVER_POS_STEP}, 100] | min }}}}"
    )


def _cover_hold(entity_id: str, held: str, action: str) -> list[dict]:
    """Fahren, solange der Taster gehalten wird; beim Loslassen (oder nach Zeitgrenze) stoppen."""
    # hold_open: offen -> schließen (sonst würde open bei 100 % nichts tun), sonst öffnen
    if action == "hold_open":
        move = {
            "choose": [
                {
                    "conditions": [{"condition": "state", "entity_id": entity_id, "state": "open"}],
                    "sequence": [{"action": "cover.close_cover", "target": {"entity_id": entity_id}}],
                }
            ],
            "default": [{"action": "cover.open_cover", "target": {"entity_id": entity_id}}],
        }
    else:
        move = {"action": "cover.close_cover", "target": {"entity_id": entity_id}}
    return [
        move,
        {
            # Auch bei Ausfall des Eingangsmoduls (unavailable) stoppen
            "wait_template": f"{{{{ not is_state('{held}', 'on') }}}}",
            "timeout": {"seconds": COVER_HOLD_TIMEOUT_S},
            "continue_on_timeout": True,
        },
        {"action": "cover.stop_cover", "target": {"entity_id": entity_id}},
    ]


def _service_for(
    hass: HomeAssistant, binding: dict, held: str | None = None
) -> tuple[list[dict], list[list[dict]]]:
    """Aufrufe einer Verknüpfung in HA-Form, für die Automation aufbereitet.

    held: Taster-Sensor, solange gedrückt. Ohne ihn können Dimm-Aktionen nicht laufen.
    Returns: (einfache Aufrufe, Halte-Abläufe je Ziel).
    """
    actions: list[dict] = []
    holds: list[list[dict]] = []
    action = binding["action"]
    for target in binding["targets"]:
        entity_id = _entity_for(hass, target["module"], target["channel"], target["kind"])
        if not entity_id:
            continue
        if entity_id.startswith("cover.") and action == "toggle":
            # Rollladen wie in der Vorlage des Nutzers: ruhend umschalten, fahrend anhalten
            actions.append(
                {
                    "choose": [
                        {
                            "conditions": [{"condition": "state", "entity_id": entity_id, "state": ["open", "closed"]}],
                            "sequence": [{"action": "cover.toggle", "target": {"entity_id": entity_id}}],
                        },
                        {
                            "conditions": [{"condition": "state", "entity_id": entity_id, "state": ["opening", "closing"]}],
                            "sequence": [{"action": "cover.stop_cover", "target": {"entity_id": entity_id}}],
                        },
                    ]
                }
            )
            continue
        if entity_id.startswith("cover.") and action in ("half", "pos_step", *HOLD_ACTIONS):
            if action == "half":
                actions.append(
                    {"action": "cover.set_cover_position", "target": {"entity_id": entity_id}, "data": {"position": COVER_HALF_POS}}
                )
            elif action == "pos_step":
                actions.append(
                    {"action": "cover.set_cover_position", "target": {"entity_id": entity_id}, "data": {"position": _cover_step_template(entity_id)}}
                )
            elif held:
                holds.append(_cover_hold(entity_id, held, action))
            continue
        if action == "full":
            # an/aus: aus -> 100 %, an -> aus (light.toggle würde bei "an" die Helligkeit ignorieren)
            actions.append(
                {
                    "choose": [
                        {
                            "conditions": [{"condition": "state", "entity_id": entity_id, "state": "on"}],
                            "sequence": [{"action": "light.turn_off", "target": {"entity_id": entity_id}}],
                        }
                    ],
                    "default": [
                        {
                            "action": "light.turn_on",
                            "target": {"entity_id": entity_id},
                            "data": {"brightness_pct": 100},
                        }
                    ],
                }
            )
        elif action == "step":
            actions.append(
                {"action": "light.turn_on", "data": {"entity_id": entity_id, "brightness_pct": _step_template(entity_id)}}
            )
        elif action in DIM_ACTIONS:
            if held:
                holds.append(hold_dim(entity_id, held, action))
        else:
            call = _call_for(entity_id, action)
            if call:
                domain, name, data = call
                actions.append({"action": f"{domain}.{name}", "data": data})
    return actions, holds


def _held_for(hass: HomeAssistant, entry_uid: str, channel: int) -> str | None:
    """Taster-Sensor eines Eingangs (an, solange er gedrückt ist)."""
    return er.async_get(hass).async_get_entity_id("binary_sensor", "mqtt", f"{entry_uid}_ch{channel:02d}")


def _test_bindings() -> list[dict]:
    """Testaufbau: Eingang 1 steuert den Kinderzimmer-Rollladen, Eingänge 2-8 schalten Relais 8-14,
    Eingänge 9-16 dimmen Testlampen 1-8. Eingang 15 + 16 als Kombi-Paar: stoppt den Rollladen."""
    bindings = []
    shutter = [{"module": "cover.kinderzimmer_rollladen", "channel": 0, "kind": "ent"}]
    bindings.append(make_binding(1, "single", "toggle", shutter))
    bindings.append(make_binding(1, "double", "half", shutter))
    bindings.append(make_binding(1, "triple", "pos_step", shutter))
    bindings.append(make_binding(1, "long", "hold_open", shutter))
    for channel in range(2, 9):
        target = [{"module": TEST_RELAY_UID, "channel": channel + 6, "kind": "ch"}]
        bindings.append(make_binding(channel, "single", "toggle", target))
    for channel in range(9, 17):
        target = [{"module": TEST_DIMMER_UID, "channel": channel - 8, "kind": "dm"}]
        bindings.append(make_binding(channel, "single", "toggle", target))
        bindings.append(make_binding(channel, "double", "full", target))
        bindings.append(make_binding(channel, "triple", "step", target))
        bindings.append(make_binding(channel, "long", "dim_auto", target))
    return bindings


def _trigger_for(hass: HomeAssistant, entry_uid: str, channel: int, mode: str, multi: bool) -> dict | None:
    """Auslöser eines Eingangs.

    Single ohne weitere Modi am Kanal: Sensor des Tasters (aus -> ein), sofort beim Drücken.
    Hat der Kanal zusätzlich Doppel/Dreifach/Lang, feuert Single erst nach der Pause als
    Ereignis-Entität, sonst würde ein Doppeldruck zuerst eine Einzelaktion auslösen.
    """
    registry = er.async_get(hass)
    nn = f"ch{channel:02d}"
    if mode == "single" and not multi:
        entity_id = registry.async_get_entity_id("binary_sensor", "mqtt", f"{entry_uid}_{nn}")
        return {"platform": "state", "entity_id": entity_id, "from": "off", "to": "on"} if entity_id else None
    entity_id = registry.async_get_entity_id("event", "mqtt", f"{entry_uid}_{nn}_{mode}")
    return event_trigger(entity_id) if entity_id else None


def _write_automations(path: str, jobs: list[tuple[str, dict, dict, str]], force: bool = False) -> list[tuple[dict, list[str]]]:
    """automations.yaml einmal lesen, die Teile aller Module fortschreiben und einmal zurückschreiben (im Executor).

    jobs: (Kennung, expected, written, Name) je Modul. Returns: (neuer written-Stand, Hinweise) je Modul.
    """
    import os

    from homeassistant.util.file import write_utf8_file_atomic
    from homeassistant.util.yaml import dump, load_yaml

    existing: list[dict] = []
    if os.path.exists(path):
        loaded = load_yaml(path)
        if isinstance(loaded, list):
            existing = loaded
    merged = existing
    results = []
    for entry_uid, expected, written, label in jobs:
        merged, new_written, conflicts = plan_module_automation(merged, entry_uid, expected, written, label, None, force)
        results.append((new_written, conflicts))
    if merged != existing:
        # In einem Zug ersetzen: ein Abbruch hinterlässt nie eine halbe Datei
        write_utf8_file_atomic(path, dump(merged))
    return results


# Wörter für die Aktions-Aliase, z. B. "Lautsprecher umschalten"
_VERBS = {
    "toggle": "umschalten",
    "on": "einschalten",
    "off": "ausschalten",
    "open": "öffnen",
    "close": "schliessen",
    "stop": "stoppen",
    "half": "50 %",
    "pos_step": "Position",
    "hold_open": "Steuerung",
    "hold_close": "Steuerung",
    "full": "an/aus",
    "step": "Helligkeit",
    "dim_up": "dimmen",
    "dim_down": "dimmen",
    "dim_auto": "dimmen",
}
# Geste am Ende des Alias, z. B. "Rollladen 1 Position dreifach"
_GESTURES = {"double": " doppel", "triple": " dreifach", "long": " lang", "kombi": " kombi"}
AUTOMATION_CATEGORY = "xtreme house"


def _device_name(hass: HomeAssistant, entity_id: str) -> str | None:
    """Name des Kanals einer Entität, sonst ihr Gerätename (Anzeigename, falls der Nutzer ihn geändert hat)."""
    entry = er.async_get(hass).async_get(entity_id)
    if not entry or not entry.device_id:
        return None
    device = dr.async_get(hass).async_get(entry.device_id)
    if not device:
        return None
    name = device.name_by_user or device.name
    if device.manufacturer != MANUFACTURER:
        return name
    idents = [ident for domain, ident in device.identifiers if domain == "mqtt"]
    return channel_name(entry.unique_id, entry.name or entry.original_name, idents, name or "", with_side=False)


async def _ensure_category(hass: HomeAssistant) -> str | None:
    """Kategorie "xtreme house" für Automationen suchen und bei Bedarf anlegen."""
    from homeassistant.helpers import category_registry as cr

    try:
        registry = cr.async_get(hass)
        for category in registry.async_list_categories(scope="automation"):
            if category.name == AUTOMATION_CATEGORY:
                return category.category_id
        return registry.async_create(scope="automation", name=AUTOMATION_CATEGORY).category_id
    except Exception:  # Kategorie ist nur Zierde: ohne sie trotzdem Automation schreiben
        _LOGGER.exception("Kategorie %s konnte nicht angelegt werden", AUTOMATION_CATEGORY)
        return None


async def _assign_category(hass: HomeAssistant, entry_uid: str) -> None:
    """Automation in die Kategorie einsortieren, sofern der Nutzer keine eigene gewählt hat.

    Die Kategorie gehört in die Entitätsregistrierung, in automations.yaml ist sie nicht erlaubt.
    """
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("automation", "automation", module_automation_id(entry_uid))
    entity = registry.async_get(entity_id) if entity_id else None
    if entity is None or entity.categories.get("automation"):
        return
    category_id = await _ensure_category(hass)
    if category_id:
        registry.async_update_entity(entity_id, categories={**entity.categories, "automation": category_id})


def _expected_parts(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, tuple[dict, dict]]:
    """Auslöser und Zweige aus den Verknüpfungen eines Moduls: {trigger_id: (auslöser, zweig)}."""
    entry_uid = input_key(entry.unique_id or "")
    bindings = entry.options.get("bindings", [])
    multi = multi_channels(bindings)
    expected: dict[str, tuple[dict, dict]] = {}
    parts: dict[str, tuple[list[dict], list[list[dict]]]] = {}
    starts: dict[str, list[dict]] = {}
    # Bei der IR Bridge ist immer nur eine Taste gedrückt, dort gibt es keine Kombi
    sensors = [] if is_ir(entry_uid) else [s for ch in range(1, 17) if (s := _held_for(hass, entry_uid, ch))]
    for binding in bindings:
        held = _held_for(hass, entry_uid, binding["channel"])
        if binding["action"] in (*DIM_ACTIONS, *HOLD_ACTIONS):
            trigger = {"platform": "state", "entity_id": held, "from": "off", "to": "on"} if held else None
        elif binding["mode"] == "kombi":
            # Firmware meldet das Paar auf dem Sammel-Topic <Eingang-UID>/event
            trigger = kombi_trigger(entry_uid, binding["channel"], binding["partner"])
        else:
            trigger = _trigger_for(
                hass, entry_uid, binding["channel"], binding["mode"], binding["channel"] in multi
            )
        actions, holds = _service_for(hass, binding, held)
        if not (trigger and (actions or holds)):
            continue
        tid = trigger_id_for(binding)
        if tid not in expected:
            # Ziel direkt aus der Verknüpfung: Aktionen können auch Auswahlen sein (ohne entity_id)
            target = next(
                (e for e in (_entity_for(hass, t["module"], t["channel"], t["kind"]) for t in binding["targets"]) if e),
                "",
            )
            verb = "senden" if target.startswith("button.") else _VERBS.get(binding["action"], binding["action"])
            trig = {**trigger, "id": tid}
            # MQTT-Auslöser (Kombi) haben keine entity_id
            trig_alias = _device_name(hass, trigger["entity_id"]) if "entity_id" in trigger else None
            if trig_alias:
                trig["alias"] = trig_alias
            # Rollladen: Name des Eingangs (wie in der Vorlage), sonst Name des Ziels
            base = trig_alias if target.startswith("cover.") and trig_alias else (_device_name(hass, target) or target)
            branch = {
                "conditions": branch_conditions(tid, trigger),
                "sequence": [],
                "alias": f"{base} {verb}{_GESTURES.get(binding['mode'], '')}",
            }
            expected[tid] = (trig, branch)
        part = parts.setdefault(tid, ([], []))
        part[0].extend(actions)
        part[1].extend(holds)
        if holds:
            long_event = er.async_get(hass).async_get_entity_id(
                "event", "mqtt", f"{entry_uid}_ch{binding['channel']:02d}_long"
            )
            starts[tid] = hold_start(held, [s for s in sensors if s != held], long_event)
    for tid, (actions, holds) in parts.items():
        expected[tid][1]["sequence"] = join_holds(actions, starts.get(tid, []), holds)
    return expected


async def async_sync_automations(hass: HomeAssistant, entries: list[ConfigEntry], force: bool = False) -> None:
    """Die Verknüpfungen der Module in ihre Automationen schreiben.

    Ergänzt und aktualisiert nur, was die Integration selbst geschrieben hat. Eigene Änderungen
    an der Automation bleiben erhalten; Abweichungen werden als Meldung angezeigt.
    Gelesen, geschrieben und neu geladen wird einmal für alle Module, das dauert bei großen Dateien Sekunden.
    """
    if not entries:
        return
    async with hass.data.setdefault(SYNC_LOCK, asyncio.Lock()):
        jobs = [
            (input_key(e.unique_id or ""), _expected_parts(hass, e), e.options.get("written", {}), e.title or e.unique_id or "")
            for e in entries
        ]
        path = hass.config.path("automations.yaml")
        results = await hass.async_add_executor_job(_write_automations, path, jobs, force)
        for entry, (entry_uid, _, _, _), (new_written, conflicts) in zip(entries, jobs, results):
            hass.config_entries.async_update_entry(entry, options={**entry.options, "written": new_written})
            if conflicts:
                await hass.services.async_call(
                    "persistent_notification",
                    "create",
                    {
                        "title": "xtreme house: Automation",
                        "message": "\n".join(conflicts),
                        "notification_id": f"xtreme_house_{entry_uid}_hinweise",
                    },
                )
        await hass.services.async_call("automation", "reload", blocking=True)
        for entry_uid, expected, _, _ in jobs:
            if expected:
                await _assign_category(hass, entry_uid)


@callback
def _merge_input_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Bis 0.1.52 hatten die Eingänge des 2.5 einen eigenen Eintrag. Seine Verknüpfungen ziehen zum Gerät um."""
    key = (entry.unique_id or "").removesuffix("_in")
    main = next((e for e in hass.config_entries.async_entries(DOMAIN) if e.unique_id == key), None)
    if main is None:
        hass.config_entries.async_update_entry(
            entry, unique_id=key, title=entry.title.removesuffix(" Eingänge"), data={**entry.data, "key": key}
        )
        return
    bindings = list(main.options.get("bindings", []))
    bindings += [b for b in entry.options.get("bindings", []) if b not in bindings]
    written = {**entry.options.get("written", {}), **main.options.get("written", {})}
    hass.config_entries.async_update_entry(
        main, options={**entry.options, **main.options, "bindings": bindings, "written": written}
    )
    # Erst wenn dieser Eintrag fertig eingerichtet ist, die Automation bleibt dabei unberührt
    hass.async_create_task(hass.config_entries.async_remove(entry.entry_id))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Modul einrichten. Automationen werden NICHT automatisch geschrieben.

    Schreiben nur über den Dienst xtreme_house.sync_automations, damit eigene Änderungen
    an den Automationen beim Start oder Speichern nie überschrieben werden.
    """
    hass.data.setdefault(DOMAIN, {"asked": set()})
    if is_input_part(entry.unique_id or ""):
        _merge_input_entry(hass, entry)
    else:
        async_link_devices(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Modul entladen."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Modul entfernen."""
    from .update import async_restore_firmware_entity

    async_restore_firmware_entity(hass, entry)
    async_link_devices(hass, removed=entry.unique_id)

