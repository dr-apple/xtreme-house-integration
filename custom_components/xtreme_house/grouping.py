"""Gruppiert die Home-Assistant-Geräte der xtreme-house-Module zu Modulen.

Die Relais-Firmware legt je Modul ein Hauptgerät (Kennung = MQTT-Kennung, z. B. relais16-kueche)
und je Kanal ein Gerät an (Kennung relais16-kueche_ch01 bzw. _rl01 für Rollläden).
Dieses Modul ist bewusst frei von Home-Assistant-Importen, damit es ohne HA testbar ist.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

MANUFACTURER = "xtreme house"

# Kanal-Geräte: <kennung>_ch01 (Schalter) oder <kennung>_rl01 (Rollladen)
_CHANNEL_ID = re.compile(r"^(?P<base>.+)_(?P<kind>ch|rl)(?P<num>\d{2})$")


@dataclass
class Channel:
    number: int
    name: str
    area: str | None
    kind: str  # "ch" = Schalter, "rl" = Rollladen


@dataclass
class Module:
    key: str  # MQTT-Kennung des Moduls, z. B. relais16-kueche
    name: str
    area: str | None
    model: str | None
    channels: list[Channel] = field(default_factory=list)


def group_devices(devices: Iterable[dict]) -> list[Module]:
    """Fasst Geräte-Angaben zu Modulen zusammen.

    Jedes Gerät ist ein dict mit: identifiers (Liste der MQTT-Kennungen), name, area,
    model, manufacturer. Geräte anderer Hersteller werden ignoriert.
    """
    modules: dict[str, Module] = {}
    for dev in devices:
        if dev.get("manufacturer") != MANUFACTURER:
            continue
        for ident in dev.get("identifiers", []):
            match = _CHANNEL_ID.match(ident)
            if match:
                key = match["base"]
                module = modules.setdefault(key, Module(key, key, None, None))
                module.channels.append(
                    Channel(int(match["num"]), dev.get("name") or ident, dev.get("area"), match["kind"])
                )
            else:
                key = ident
                module = modules.setdefault(key, Module(key, dev.get("name") or key, None, None))
                module.name = dev.get("name") or module.name
                module.area = dev.get("area")
                module.model = dev.get("model")
    for module in modules.values():
        module.channels.sort(key=lambda c: c.number)
    return sorted(modules.values(), key=lambda m: m.key)
