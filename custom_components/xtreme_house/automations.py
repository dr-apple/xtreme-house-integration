"""Automationen aus den Verknüpfungen bauen. Frei von Home-Assistant-Importen (testbar)."""

from __future__ import annotations

# Präfix aller Automationen, die die Integration verwaltet. Fremde Automationen bleiben unberührt.
AUTO_PREFIX = "xtreme_house_"


def owned_prefix(entry_uid: str) -> str:
    """Präfix der Automationen eines Eingangsmoduls."""
    return f"{AUTO_PREFIX}{entry_uid}_"


def module_automation_id(entry_uid: str) -> str:
    """Eine Automation je Eingangsmodul, für alle Kanäle."""
    return f"{owned_prefix(entry_uid)}alle_kanaele"


def build_module_automation(entry_uid: str, branches: list[dict], label: str) -> dict:
    """Eine Automation für ein Eingangsmodul.

    Auslöser ist die Entität jedes genutzten Eingangs (kein MQTT-Topic). Je Auslöser-ID ein Zweig;
    mehrere Verknüpfungen am selben Eingang landen im selben Zweig.

    branches: [{"trigger_id": "ch13_single", "trigger": {"platform": "state", "entity_id": "...", ...},
                "actions": [{"service": "switch.toggle", "data": {"entity_id": "..."}}]}, ...]
    """
    triggers: dict[str, dict] = {}
    actions: dict[str, list[dict]] = {}
    for branch in branches:
        tid = branch["trigger_id"]
        triggers.setdefault(tid, {**branch["trigger"], "id": tid})
        actions.setdefault(tid, []).extend(branch["actions"])
    choose = [
        {
            "conditions": [{"condition": "trigger", "id": tid}],
            "sequence": [{"action": a["service"], "data": a["data"]} for a in actions[tid]],
        }
        for tid in triggers
    ]
    return {
        "id": module_automation_id(entry_uid),
        "alias": f"xtreme house: {label}",
        "description": "Von der Integration xtreme house angelegt. Beim Speichern der Zuordnung "
        "in der Integration wird sie neu geschrieben.",
        "mode": "single",
        "trigger": list(triggers.values()),
        "action": [{"choose": choose}] if choose else [],
    }


def merge_automations(existing: list[dict], entry_uid: str, new: list[dict]) -> list[dict]:
    """Alle Automationen dieses Moduls ersetzen, fremde Einträge unverändert lassen."""
    prefix = owned_prefix(entry_uid)
    kept = [item for item in existing if not str(item.get("id", "")).startswith(prefix)]
    return kept + new
