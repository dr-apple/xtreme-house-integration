"""Zeitplan der Module: Format der Geräte lesen, prüfen und beschreiben.

Bewusst frei von Home-Assistant-Importen, damit es ohne HA testbar ist. Format wie in week_plan.h aus
xtreme-house-core: {"on": true, "slots": [{"on": true, "d": 31, "t": "06:45", "c": 1, "a": "open"}]}
"""

from __future__ import annotations

import json
import re

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DAY_NAMES = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
ACTION_NAMES = {"off": "Aus", "on": "An", "open": "Auf", "close": "Zu", "pos": "Position", "dim": "Helligkeit", "send": "Senden"}
WITH_VALUE = ("pos", "dim")

_TIME = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)(?::\d\d)?$")


def parse_plan(payload: str) -> dict | None:
    """Vom Gerät gemeldeter Plan, None bei unbekanntem Format."""
    try:
        data = json.loads(payload)
        return {"on": bool(data["on"]), "slots": [clean_slot(s) for s in data["slots"]]}
    except (ValueError, KeyError, TypeError):
        return None


def parse_info(payload: str) -> dict | None:
    """Was sich planen lässt: {"max": 16, "ch": [{"c": 1, "n": "Rollladen", "a": ["open", "close", "pos"]}]}."""
    try:
        data = json.loads(payload)
        channels = [
            {"c": int(c["c"]), "n": str(c["n"]), "a": [a for a in c["a"] if a in ACTION_NAMES]} for c in data["ch"]
        ]
        return {"max": int(data["max"]), "ch": channels}
    except (ValueError, KeyError, TypeError):
        return None


def clean_slot(slot: dict) -> dict:
    """Eine Schaltzeit prüfen und in die Schreibweise des Geräts bringen. ValueError nennt den Fehler."""
    match = _TIME.match(str(slot["t"]))
    if not match:
        raise ValueError(f"Uhrzeit {slot['t']!r} ist ungültig")
    days, channel, action = int(slot["d"]), int(slot["c"]), slot["a"]
    if not 1 <= days <= 127:
        raise ValueError("Mindestens ein Wochentag fehlt")
    if action not in ACTION_NAMES:
        raise ValueError(f"Aktion {action!r} ist unbekannt")
    result = {"on": bool(slot.get("on", True)), "d": days, "t": f"{match[1]}:{match[2]}", "c": channel, "a": action}
    if action in WITH_VALUE:
        if slot.get("v") is None:
            raise ValueError("Der Wert in Prozent fehlt")
        value = int(slot["v"])
        if not 0 <= value <= 100:
            raise ValueError("Der Wert muss zwischen 0 und 100 liegen")
        result["v"] = value
    return result


def check_slots(slots: list[dict], info: dict) -> list[dict]:
    """Neue Schaltzeiten gegen das prüfen, was das Gerät kann, nach Uhrzeit sortiert."""
    if len(slots) > info["max"]:
        raise ValueError(f"Das Gerät speichert höchstens {info['max']} Schaltzeiten")
    actions = {c["c"]: c["a"] for c in info["ch"]}
    cleaned = [clean_slot(s) for s in slots]
    for slot in cleaned:
        if slot["a"] not in actions.get(slot["c"], []):
            raise ValueError(f"Kanal {slot['c']} kann „{ACTION_NAMES[slot['a']]}“ nicht")
    return sorted(cleaned, key=lambda s: s["t"])


def same_plan(a: dict | None, b: dict | None) -> bool:
    """Gleicher Plan, die Reihenfolge gleicher Uhrzeiten zählt nicht."""
    def norm(plan: dict) -> tuple:
        return plan["on"], sorted(json.dumps(s, sort_keys=True) for s in plan["slots"])

    return a is not None and b is not None and norm(a) == norm(b)


def days_text(bits: int) -> str:
    """31 -> „Mo–Fr“, 96 -> „Sa–So“, 127 -> „täglich“, 5 -> „Mo, Mi“."""
    if bits == 127:
        return "täglich"
    parts, day = [], 0
    while day < 7:
        end = day
        while end < 7 and bits >> end & 1:
            end += 1
        if end - day >= 2:
            parts.append(f"{DAY_NAMES[day]}–{DAY_NAMES[end - 1]}")
        elif end > day:
            parts.append(DAY_NAMES[day])
        day = max(end, day + 1)
    return ", ".join(parts)


def slot_text(slot: dict, info: dict) -> str:
    """Eine Schaltzeit als Text, z. B. „Mo–Fr 06:45 · Rollladen: Auf“."""
    channel = next((c for c in info["ch"] if c["c"] == slot["c"]), None)
    action = ACTION_NAMES[slot["a"]] + (f" {slot['v']} %" if slot["a"] in WITH_VALUE else "")
    text = f"{days_text(slot['d'])} {slot['t']} · {channel['n'] if channel else 'Kanal ' + str(slot['c'])}: {action}"
    if not slot["on"]:
        return f"{text} (pausiert)"
    return text if channel and slot["a"] in channel["a"] else f"{text} (passt nicht zur Betriebsart)"


def from_service(slot: dict) -> dict:
    """Schaltzeit aus dem Dienst: {days: [mon, tue], time: "06:45", channel: 1, action: open, position: 50}."""
    days = slot.get("days") or DAYS
    return {
        "on": slot.get("enabled", True),
        "d": sum(1 << DAYS.index(d) for d in dict.fromkeys(days)),
        "t": slot["time"],
        "c": slot.get("channel", 1),
        "a": slot["action"],
        "v": slot.get("position"),
    }


def to_service(slot: dict) -> dict:
    """Umkehrung von from_service, für die Antwort von get_schedule."""
    result = {
        "days": [d for i, d in enumerate(DAYS) if slot["d"] >> i & 1],
        "time": slot["t"],
        "channel": slot["c"],
        "action": slot["a"],
        "enabled": slot["on"],
    }
    if "v" in slot:
        result["position"] = slot["v"]
    return result
