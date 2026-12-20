"""xtreme house: Module aus MQTT-Discovery finden und neue Module melden."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, SOURCE_DISCOVERY
from .discovery import async_find_modules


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


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Eingerichtetes Modul laden."""
    hass.data.setdefault(DOMAIN, {"asked": set()})[entry.entry_id] = {"key": entry.unique_id}
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Modul entfernen."""
    hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return True
