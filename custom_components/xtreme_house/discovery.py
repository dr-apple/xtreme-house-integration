"""Findet die xtreme-house-Module in der Home-Assistant-Geräteverwaltung.

Die Module melden sich über MQTT-Discovery an. Home Assistant legt dafür Geräte an,
die Integration liest sie nur aus und gruppiert sie zu Modulen.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr

from .grouping import MANUFACTURER, Module, group_devices


def async_find_modules(hass: HomeAssistant) -> list[Module]:
    """Alle xtreme-house-Module in Home Assistant, gruppiert nach Hauptgerät."""
    devreg = dr.async_get(hass)
    areareg = ar.async_get(hass)
    devices: list[dict] = []
    for device in devreg.devices.values():
        if device.manufacturer != MANUFACTURER:
            continue
        mqtt_ids = [ident for domain, ident in device.identifiers if domain == "mqtt"]
        if not mqtt_ids:
            continue
        area = areareg.async_get_area(device.area_id) if device.area_id else None
        devices.append(
            {
                "identifiers": mqtt_ids,
                "name": device.name_by_user or device.name,
                "area": area.name if area else None,
                "model": device.model,
                "manufacturer": device.manufacturer,
            }
        )
    return group_devices(devices)
