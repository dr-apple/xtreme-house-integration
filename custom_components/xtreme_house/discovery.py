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

from .grouping import MANUFACTURER, Module, group_devices, real_channels

# Entitäten eines Kanals, z. B. xh16io_ch04_single (Zu-Seite eines Tores)
_CHANNEL_ENTITY = re.compile(r"^(?P<base>.+)_ch(?P<num>\d{2})_")


def _devices(devreg: dr.DeviceRegistry):
    """Alle Geräte. Neuere HA-Versionen liefern beim Durchlaufen die Geräte, ältere nur ihre IDs."""
    for item in devreg.devices:
        yield devreg.async_get(item) if isinstance(item, str) else item


def async_module_device(hass: HomeAssistant, key: str) -> dr.DeviceEntry | None:
    """Hauptgerät eines Moduls, wie es das Modul über MQTT anmeldet."""
    return next(
        (d for d in _devices(dr.async_get(hass)) if d.manufacturer == MANUFACTURER and ("mqtt", key) in d.identifiers), None
    )


def async_find_modules(hass: HomeAssistant) -> list[Module]:
    """Alle xtreme-house-Module in Home Assistant, gruppiert nach Hauptgerät."""
    devreg = dr.async_get(hass)
    areareg = ar.async_get(hass)
    entreg = er.async_get(hass)
    cover_ids = {e.unique_id for e in entreg.entities.values() if e.domain == "cover" and e.platform == "mqtt"}
    devices: list[dict] = []
    for device in _devices(devreg):
        if device.manufacturer != MANUFACTURER:
            continue
        mqtt_ids = real_channels([ident for domain, ident in device.identifiers if domain == "mqtt"], cover_ids)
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
