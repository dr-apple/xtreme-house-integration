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
# Modell der Kanal-Geräte des DC-Dimmers. Ihre Kennung endet wie bei Schaltern auf _chNN
DIMMER_MODEL = "DC-Dimmer"
# Ihre Kanäle sind gespeicherte IR-Befehle: Empfang als Taster, Senden über einen Knopf
IR_MODEL = "IR Bridge"

# Kanal-Geräte: <kennung>_ch01 (Schalter) oder <kennung>_rl01 (Rollladen)
_CHANNEL_ID = re.compile(r"^(?P<base>.+)_(?P<kind>ch|rl)(?P<num>\d{2})$")

# Die IR Bridge legt je Gerätename ein Gerät an, der Raum steckt als Prüfsumme mit in der Kennung: <kennung>_g01_3fa2.
# Es ist kein eigenes Modul, die Befehle darin gehören zur Bridge. Das Eingangsmodul fasst so Taster zusammen: <kennung>_g07
_GROUP = re.compile(r"^(?P<base>.+)_g\d{2}(?:_[0-9a-f]{4})?$")


@dataclass
class Channel:
    number: int
    name: str
    area: str | None
    kind: str  # "ch" = Schalter, "rl" = Rollladen, "dm" = Dimmer-Kanal, "ir" = IR-Befehl


@dataclass
class Module:
    key: str  # MQTT-Kennung des Moduls, z. B. relais16-kueche
    name: str
    area: str | None
    model: str | None
    channels: list[Channel] = field(default_factory=list)


# Zusätze im Namen der Entitäten eines Kanals, z. B. „Eingang 1 Doppel“
_PARTS = ("Einzel", "Doppel", "Dreifach", "Lang", "Gekoppelt", "Eingangsart", "Empfang")
# Kennung einer Kanal-Entität: <kennung>_ch01, <kennung>_ch01_single
_ENTITY_ID = re.compile(r"^(?P<ident>(?P<base>.+)_(?P<kind>ch|rl)\d{2})(?:_.+)?$")


def entity_channel(unique_id: str) -> str | None:
    """Kanal-Kennung einer Entität. Bei Rollläden zählt nur der Rollladen selbst, nicht seine Einstellungen."""
    match = _ENTITY_ID.match(unique_id)
    if not match or (match["kind"] == "rl" and match["ident"] != unique_id):
        return None
    return match["ident"]


def channel_label(entity_name: str | None) -> str:
    """Name des Kanals aus dem Namen einer seiner Entitäten: „Eingang 1 Doppel“ -> „Eingang 1“."""
    name = (entity_name or "").strip()
    for part in _PARTS:
        name = name.removesuffix(f" {part}")
    return "" if name in _PARTS else name.strip()


def channel_name(
    unique_id: str, entity_name: str | None, idents: Iterable[str], device_name: str, with_side: bool = True
) -> str:
    """Anzeigename des Kanals, zu dem eine Entität gehört.

    Meist hat jeder Kanal ein eigenes Gerät, dann heißt er wie das Gerät. Beim xtreme house 2.5 stehen mehrere
    Kanäle in einem Gerät, dann zählt der Name der Entität. with_side: die Zu-Seite eines Tores mit angeben.
    """
    ident = entity_channel(unique_id)
    if ident is None or ident in idents:
        return device_name
    label = channel_label(entity_name)
    if any(_GROUP.match(i) for i in idents):
        return f"{device_name} {label}".strip()
    # Zu-Seite eines Tores: das Gerät gehört dem Nachbarkanal desselben Moduls
    if any((m := _CHANNEL_ID.match(i)) and m["base"] == ident.rpartition("_")[0] for i in idents):
        return f"{device_name} {label}".strip() if with_side else device_name
    return label or device_name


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
            if _GROUP.match(ident):
                continue
            match = _CHANNEL_ID.match(ident)
            if match:
                key = match["base"]
                module = modules.setdefault(key, Module(key, key, None, None))
                is_dimmer = match["kind"] == "ch" and (dev.get("model") or "").startswith(DIMMER_MODEL)
                kind = "dm" if is_dimmer else "ir" if dev.get("model") == IR_MODEL else match["kind"]
                module.channels.append(Channel(int(match["num"]), dev.get("name") or ident, dev.get("area"), kind))
            else:
                key = ident
                module = modules.setdefault(key, Module(key, dev.get("name") or key, None, None))
                module.name = dev.get("name") or module.name
                module.area = dev.get("area")
                module.model = dev.get("model")
    for module in modules.values():
        module.channels.sort(key=lambda c: c.number)
    return sorted(modules.values(), key=lambda m: m.key)


def real_channels(idents: list[str], cover_ids: set[str]) -> list[str]:
    """Rollladen-Kennungen ohne Rollladen entfernen.

    Die Relais-Firmware meldet die Laufzeit von Summer und Zeitschalter unter <kennung>_rlNN.
    Das Gerät hat dann nur eine Zahl zum Einstellen und wäre in der Zielliste doppelt.
    """
    return [i for i in idents if not ((m := _CHANNEL_ID.match(i)) and m["kind"] == "rl") or i in cover_ids]


def refresh_kinds(bindings: list[dict], modules: list[Module]) -> list[dict]:
    """Zielart gespeicherter Verknüpfungen angleichen: Dimmer-Kanäle waren bis 0.1.35 als Schalter gespeichert."""
    dimmers = {(m.key, c.number) for m in modules for c in m.channels if c.kind == "dm"}
    return [
        {
            **b,
            "targets": [
                {**t, "kind": "dm"} if t["kind"] == "ch" and (t["module"], t["channel"]) in dimmers else t
                for t in b["targets"]
            ],
        }
        for b in bindings
    ]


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
    Sind beide Räume bekannt und verschieden, passt es nicht: „Licht rechts“ gibt es in vielen Räumen.
    Kanäle ohne Namensbezug werden nicht vorgeschlagen.
    """
    wanted = _words(source_name)
    scored: list[tuple[int, str, Channel]] = []
    for module in modules:
        for channel in module.channels:
            if channel.name.lower() == "belegt":
                continue
            if source_area and channel.area and channel.area != source_area:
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
