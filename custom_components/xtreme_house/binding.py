"""Verknüpfungen Taster -> Ausgänge. Frei von Home-Assistant-Importen (testbar)."""

from __future__ import annotations

import re

MODES = ("single", "double", "long")
ACTIONS = ("toggle", "on", "off", "open", "close", "stop")
# Welche Aktionen zu welchem Ziel passen: ch = Schalter, rl = Rollladen
ACTIONS_FOR_KIND = {
    "ch": ("toggle", "on", "off"),
    "rl": ("toggle", "open", "close", "stop"),
}
# Ereignis vom Taster-Modul: "ch03:single"
_EVENT = re.compile(r"^ch(?P<num>\d{2}):(?P<mode>single|double|long)$")


def parse_event(payload: str) -> tuple[int, str] | None:
    """Ereignis vom Taster lesen: "ch03:double" -> (3, "double")."""
    match = _EVENT.match(payload.strip())
    if not match:
        return None
    return int(match["num"]), match["mode"]


def make_binding(channel: int, mode: str, action: str, targets: list[dict]) -> dict:
    """Eine Verknüpfung. targets: [{"module": "relais16-kueche", "channel": 2, "kind": "ch"}]."""
    if mode not in MODES:
        raise ValueError(f"unbekannter Modus {mode}")
    if action not in ACTIONS:
        raise ValueError(f"unbekannte Aktion {action}")
    for target in targets:
        if action not in ACTIONS_FOR_KIND.get(target["kind"], ()):
            raise ValueError(f"Aktion {action} passt nicht zu {target['kind']}")
    return {"channel": channel, "mode": mode, "action": action, "targets": targets}


def bindings_for(bindings: list[dict], channel: int, mode: str) -> list[dict]:
    """Alle Verknüpfungen für Kanal und Modus."""
    return [b for b in bindings if b["channel"] == channel and b["mode"] == mode]


def unique_id_for(module: str, channel: int, kind: str) -> str:
    """Eindeutige Kennung des Kanal-Geräts, wie die Relais-Firmware sie vergibt."""
    suffix = "ch" if kind == "ch" else "rl"
    return f"{module}_{suffix}{channel:02d}"


# Home-Assistant-Dienst je Ziel und Aktion
SERVICES = {
    ("ch", "toggle"): ("homeassistant", "toggle"),
    ("ch", "on"): ("homeassistant", "turn_on"),
    ("ch", "off"): ("homeassistant", "turn_off"),
    ("rl", "toggle"): ("cover", "toggle"),
    ("rl", "open"): ("cover", "open_cover"),
    ("rl", "close"): ("cover", "close_cover"),
    ("rl", "stop"): ("cover", "stop_cover"),
}
