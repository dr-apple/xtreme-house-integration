"""Findet die xtreme-house-Module in der Home-Assistant-Geräteverwaltung.

Die Module melden sich über MQTT-Discovery an. Home Assistant legt dafür Geräte an,
die Integration liest sie nur aus und gruppiert sie zu Modulen.
"""

from __future__ import annotations

import re

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .grouping import MANUFACTURER, Module, group_devices

# Entitäten eines Kanals, z. B. xh16io_ch04_single (Zu-Seite eines Tores)
_CHANNEL_ENTITY = re.compile(r"^(?P<base>.+)_ch(?P<num>\d{2})_")


def async_find_modules(hass: HomeAssistant) -> list[Module]:
    """Alle xtreme-house-Module in Home Assistant, gruppiert nach Hauptgerät."""
    devreg = dr.async_get(hass)
    areareg = ar.async_get(hass)
    devices: list[dict] = []
    # Neuere HA-Versionen liefern beim Durchlaufen die Geräte, ältere nur ihre IDs
    for item in devreg.devices:
        device = devreg.async_get(item) if isinstance(item, str) else item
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

    # Kanäle, die nur als Entität existieren (z. B. Zu-Seite ch04 ohne eigenes Gerät)
    present = {ident for d in devices for ident in d["identifiers"]}
    entreg = er.async_get(hass)
    for entity in entreg.entities.values():
        if entity.platform != "mqtt" or not entity.unique_id or not entity.device_id:
            continue
        match = _CHANNEL_ENTITY.match(entity.unique_id)
        if not match:
            continue
        ident = f"{match['base']}_ch{match['num']}"
        if ident in present:
            continue
        device = devreg.async_get(entity.device_id)
        if device is None or device.manufacturer != MANUFACTURER:
            continue
        label = (entity.original_name or "").removesuffix(" Einzel").strip()
        base_name = device.name_by_user or device.name or ""
        area = areareg.async_get_area(device.area_id) if device.area_id else None
        devices.append(
            {
                "identifiers": [ident],
                "name": f"{base_name} {label}".strip(),
                "area": area.name if area else None,
                "model": device.model,
                "manufacturer": MANUFACTURER,
            }
        )
        present.add(ident)
    return group_devices(devices)
