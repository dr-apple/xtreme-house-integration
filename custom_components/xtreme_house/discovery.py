"""Findet die xtreme-house-Module in der Home-Assistant-Geräteverwaltung.

Die Module melden sich über MQTT-Discovery an. Home Assistant legt dafür Geräte an,
die Integration liest sie nur aus und gruppiert sie zu Modulen.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .firmware import is_own_button
from .grouping import MANUFACTURER, Module, channel_name, entity_channel, group_devices, real_channels


def _devices(devreg: dr.DeviceRegistry):
    """Alle Geräte. Neuere HA-Versionen liefern beim Durchlaufen die Geräte, ältere nur ihre IDs."""
    for item in devreg.devices:
        yield devreg.async_get(item) if isinstance(item, str) else item


def async_own_devices(hass: HomeAssistant) -> dict[str, dr.DeviceEntry]:
    """Alle xtreme-house-Geräte nach ihrer MQTT-Kennung."""
    return {
        ident: d for d in _devices(dr.async_get(hass)) if d.manufacturer == MANUFACTURER
        for domain, ident in d.identifiers if domain == "mqtt"
    }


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

    # Kanäle, die nur als Entität existieren: Zu-Seite eines Tores, mehrere Kanäle in einem Gerät (xtreme house 2.5)
    present = {ident for d in devices for ident in d["identifiers"]}
    # Hauptentität zuerst, sie trägt den Namen des Kanals
    entities = sorted((e for e in entreg.entities.values() if e.platform == "mqtt" and e.unique_id and e.device_id),
                      key=lambda e: (entity_channel(e.unique_id) != e.unique_id, e.unique_id))
    for entity in entities:
        ident = entity_channel(entity.unique_id)
        if not ident or ident in present or is_own_button(ident) or not real_channels([ident], cover_ids):
            continue
        device = devreg.async_get(entity.device_id)
        if device is None or device.manufacturer != MANUFACTURER:
            continue
        idents = [i for domain, i in device.identifiers if domain == "mqtt"]
        base_name = device.name_by_user or device.name or ""
        area_id = entity.area_id or device.area_id
        area = areareg.async_get_area(area_id) if area_id else None
        shared = {"area": area.name if area else None, "model": device.model, "manufacturer": MANUFACTURER}
        name = channel_name(entity.unique_id, entity.name or entity.original_name, idents, base_name)
        devices.append({"identifiers": [ident], "name": name, **shared})
        present.add(ident)
        module = ident.rpartition("_")[0]
        if module not in present and module.endswith("_in"):
            # Eingänge ohne eigenes Hauptgerät (xtreme house 2.5)
            main = async_module_device(hass, module.removesuffix("_in"))
            title = (main.name_by_user or main.name) if main else base_name
            devices.append({"identifiers": [module], "name": f"{title} Eingänge", **shared})
            present.add(module)
    return group_devices(devices)
