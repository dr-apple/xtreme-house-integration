"""xtreme house: Module finden, neue Module melden und Taster mit Ausgängen verknüpfen."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .automations import build_module_automation, merge_automations
from .binding import unique_id_for
from .const import DOMAIN, SOURCE_DISCOVERY
from .discovery import async_find_modules

# Plattformen, auf denen Kanal-Geräte der Relais-Firmware als Entität liegen können
_CHANNEL_DOMAINS = ("switch", "light", "fan", "siren", "valve", "lock")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Domain einrichten: Änderungen an Geräten beobachten."""
    hass.data.setdefault(DOMAIN, {"asked": set()})

    @callback
    def _devices_changed(_event: Event) -> None:
        hass.async_create_task(async_check_new_modules(hass))

    @callback
    def _started(_event: Event) -> None:
        hass.async_create_task(async_check_new_modules(hass))

    hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, _devices_changed)
    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _started)
    return True


async def async_check_new_modules(hass: HomeAssistant) -> None:
    """Startet je neuem, noch nicht eingerichtetem Modul einen Hinweis (Discovery-Flow)."""
    store = hass.data.setdefault(DOMAIN, {"asked": set()})
    configured = {entry.unique_id for entry in hass.config_entries.async_entries(DOMAIN)}
    for module in async_find_modules(hass):
        if module.key in configured or module.key in store["asked"]:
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
    if kind == "rl":
        return registry.async_get_entity_id("cover", "mqtt", uid)
    for domain in _CHANNEL_DOMAINS:
        entity_id = registry.async_get_entity_id(domain, "mqtt", uid)
        if entity_id:
            return entity_id
    return None


# Schalter-Arten, bei denen "umschalten" als expliziter Ein/Aus-Befehl gesendet wird
_EXPLICIT_DOMAINS = ("switch", "light", "fan", "siren")


def _call_for(entity_id: str, action: str) -> tuple[str, str, dict] | None:
    """Dienst für eine Entität und Aktion. Schloss und Ventil haben eigene Dienste."""
    domain = entity_id.split(".", 1)[0]
    if domain == "lock":
        # Summer und Tür: Tastendruck entsperrt (Impuls macht die Relais-Firmware)
        services = {"toggle": "unlock", "on": "unlock", "off": "lock"}
        return ("lock", services[action], {"entity_id": entity_id}) if action in services else None
    if domain == "valve":
        services = {"on": "open_valve", "off": "close_valve"}
        return ("valve", services[action], {"entity_id": entity_id}) if action in services else None
    if domain == "cover":
        services = {"toggle": "toggle", "open": "open_cover", "close": "close_cover", "stop": "stop_cover"}
        return ("cover", services[action], {"entity_id": entity_id}) if action in services else None
    services = {"toggle": "toggle", "on": "turn_on", "off": "turn_off"}
    if action not in services:
        return None
    return ("homeassistant", services[action], {"entity_id": entity_id})


def _service_for(hass: HomeAssistant, binding: dict) -> list[dict]:
    """Dienstaufrufe einer Verknüpfung, für die Automation aufbereitet."""
    actions = []
    for target in binding["targets"]:
        entity_id = _entity_for(hass, target["module"], target["channel"], target["kind"])
        if not entity_id:
            continue
        call = _call_for(entity_id, binding["action"])
        if call:
            domain, name, data = call
            actions.append({"service": f"{domain}.{name}", "data": data})
    return actions


def _write_automations(path: str, entry_uid: str, new: list[dict]) -> None:
    """automations.yaml lesen, eigene Einträge ersetzen und zurückschreiben (im Executor)."""
    import os

    from homeassistant.util.yaml import dump, load_yaml

    existing: list[dict] = []
    if os.path.exists(path):
        loaded = load_yaml(path)
        if isinstance(loaded, list):
            existing = loaded
    merged = merge_automations(existing, entry_uid, new)
    if merged != existing:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(dump(merged))


async def async_sync_automations(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Die Verknüpfungen des Eingangsmoduls als eine Automation in Home Assistant schreiben."""
    entry_uid = entry.unique_id or ""
    branches = []
    for binding in entry.options.get("bindings", []):
        actions = _service_for(hass, binding)
        if actions:
            branches.append({"channel": binding["channel"], "mode": binding["mode"], "actions": actions})
    new = [build_module_automation(entry_uid, branches, entry.title or entry_uid)] if branches else []
    path = hass.config.path("automations.yaml")
    await hass.async_add_executor_job(_write_automations, path, entry_uid, new)
    await hass.services.async_call("automation", "reload", blocking=True)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Modul einrichten. Verknüpfungen werden als Automationen angelegt, sobald Home Assistant läuft."""
    hass.data.setdefault(DOMAIN, {"asked": set()})

    async def _sync(_event: Event | None = None) -> None:
        await async_sync_automations(hass, entry)

    if hass.is_running:
        hass.async_create_task(_sync())
    else:
        unsub_started = hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _sync)
        entry.async_on_unload(unsub_started)
    entry.async_on_unload(entry.add_update_listener(_options_changed))
    return True


async def _options_changed(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Nach dem Speichern der Zuordnung die Automationen neu schreiben."""
    await async_sync_automations(hass, entry)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Modul entfernen."""
    return True

