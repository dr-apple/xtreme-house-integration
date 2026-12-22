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


_STOPWORDS = {"licht", "der", "die", "das", "und", "im", "in", "am"}


def _words(text: str) -> set[str]:
    cleaned = text.lower().replace("-", " ").replace("_", " ")
    # Reine Zahlen (Kanalnummern wie „1“) zählen nicht als Namensbezug
    return {w for w in cleaned.split() if w and w not in _STOPWORDS and not w.isdigit()}


def _same_word(a: str, b: str) -> bool:
    """Gleiches Wort oder ein Wortanfang von mindestens 4 Buchstaben (Garage ~ Garagentor)."""
    if a == b:
        return True
    shorter = min(len(a), len(b))
    return shorter >= 4 and (a.startswith(b) or b.startswith(a))


def suggest_targets(
    source_name: str, source_area: str | None, modules: list[Module]
) -> list[tuple[str, Channel]]:
    """Vorschläge für Ziele: passende Kanäle nach Name und Raum, bestes zuerst.

    Jedes Namenswort, das ein Wort des Ziels trifft (gleich oder Wortanfang), zählt doppelt,
    ein gleicher Raum einmal dazu. Kanalnummern spielen keine Rolle.
    Kanäle ohne Namensbezug werden nicht vorgeschlagen.
    """
    wanted = _words(source_name)
    scored: list[tuple[int, str, Channel]] = []
    for module in modules:
        for channel in module.channels:
            if channel.name.lower() == "belegt":
                continue
            target_words = _words(channel.name)
            hits = sum(1 for w in wanted if any(_same_word(w, t) for t in target_words))
            score = 2 * hits
            if score and source_area and channel.area == source_area:
                score += 1
            if score:
                scored.append((score, module.key, channel))
    scored.sort(key=lambda t: (-t[0], t[1], t[2].number))
    return [(key, ch) for _, key, ch in scored]
