"""Verknüpfungen Taster -> Ausgänge. Frei von Home-Assistant-Importen (testbar)."""

from __future__ import annotations

import json

MODES = ("single", "double", "triple", "long", "kombi")
ACTIONS = (
    "toggle", "on", "off", "open", "close", "stop", "full", "step", "dim_up", "dim_down", "dim_auto",
    "half", "pos_step", "hold_open", "hold_close",
)
# Welche Aktionen zu welchem Ziel passen: ch = Schalter, rl = Rollladen, dm = Dimmer-Kanal
ACTIONS_FOR_KIND = {
    "ch": ("toggle", "on", "off"),
    "rl": ("toggle", "open", "close", "stop", "half", "pos_step", "hold_open", "hold_close"),
    "dm": ("toggle", "on", "off", "full", "step", "dim_up", "dim_down", "dim_auto"),
    # ent: beliebige Entity (z. B. Tasmota-Rollladen), module = entity_id
    "ent": ("toggle", "open", "close", "stop", "half", "pos_step", "hold_open", "hold_close"),
}
# Dimmstufen: "step" ändert um diesen Anteil in Prozent, "dim_*" läuft beim Halten in dieser Schrittweite
DIM_STEP_PCT = 10
DIM_HOLD_STEP_PCT = 3
# Haltezeit, bevor Dimmen beginnt (ms)
DIM_HOLD_START_MS = 500
# Ab dieser Helligkeit (Prozent) geht "step" runter, darunter hoch
DIM_HALF_PCT = 50
# Richtung bei dim_auto: unter dieser Helligkeit (0-255) hoch, sonst runter
DIM_AUTO_SPLIT = 127
DIM_ACTIONS = ("dim_up", "dim_down", "dim_auto")
# Rollladen: Doppel = auf 50 %, Dreifach = 10-%-Schritte (wie Licht), Lang = fahren, solange gehalten
COVER_HALF_POS = 50
COVER_POS_STEP = 10
HOLD_ACTIONS = ("hold_open", "hold_close")
# Sicherheitsgrenze, falls der Sensor beim Loslassen nicht meldet (Sekunden)
COVER_HOLD_TIMEOUT_S = 60
def parse_event(payload: str) -> tuple[int, str] | None:
    """Ereignis vom Taster lesen. Payload: {"ch": 3, "event_type": "single"} -> (3, "single")."""
    try:
        data = json.loads(payload)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    channel, mode = data.get("ch"), data.get("event_type")
    if not isinstance(channel, int) or isinstance(channel, bool) or mode not in MODES:
        return None
    return channel, mode


def make_binding(channel: int, mode: str, action: str, targets: list[dict], partner: int | None = None) -> dict:
    """Eine Verknüpfung. targets: [{"module": "relais16-kueche", "channel": 2, "kind": "ch"}].

    Kombi (mode "kombi"): zwei Taster gleichzeitig. channel und partner werden sortiert gespeichert,
    so wie die Firmware das Paar meldet (kleiner Kanal zuerst).
    """
    if mode not in MODES:
        raise ValueError(f"unbekannter Modus {mode}")
    if action not in ACTIONS:
        raise ValueError(f"unbekannte Aktion {action}")
    for target in targets:
        if action not in ACTIONS_FOR_KIND.get(target["kind"], ()):
            raise ValueError(f"Aktion {action} passt nicht zu {target['kind']}")
    binding = {"channel": channel, "mode": mode, "action": action, "targets": targets}
    if mode == "kombi":
        if partner is None or partner == channel:
            raise ValueError("Kombi braucht zwei verschiedene Taster")
        binding["channel"], binding["partner"] = min(channel, partner), max(channel, partner)
    return binding


def action_for(channel: int, kind: str) -> str:
    """Aktion für einen Eingangskanal und Zielart.

    Rollladen/Tor (rl): ungerade Kanäle = Auf (öffnen), gerade = Zu (schließen).
    Schalter (ch): umschalten.
    """
    if kind == "rl":
        return "open" if channel % 2 else "close"
    return "toggle"


def bindings_for(bindings: list[dict], channel: int, mode: str) -> list[dict]:
    """Alle Verknüpfungen für Kanal und Modus."""
    return [b for b in bindings if b["channel"] == channel and b["mode"] == mode]


def unique_id_for(module: str, channel: int, kind: str) -> str:
    """Eindeutige Kennung des Kanal-Geräts, wie die Relais-Firmware sie vergibt."""
    suffix = {"rl": "rl"}.get(kind, "ch")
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
