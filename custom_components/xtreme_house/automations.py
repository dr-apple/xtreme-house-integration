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
    """Eine Automation für ein Eingangsmodul: ein Zweig je Verknüpfung.

    branches: [{"channel": 13, "mode": "single", "actions": [{"service": ..., "data": ...}]}, ...]
    """
    choose = []
    for branch in branches:
        choose.append(
            {
                "conditions": [
                    {
                        "condition": "template",
                        "value_template": "{{ trigger.payload_json.ch == "
                        f"{branch['channel']} and trigger.payload_json.event_type == '{branch['mode']}' }}}}",
                    }
                ],
                "sequence": [{"service": a["service"], "data": a["data"]} for a in branch["actions"]],
            }
        )
    return {
        "id": module_automation_id(entry_uid),
        "alias": f"xtreme house: {label}",
        "description": "Von der Integration xtreme house angelegt. Beim Speichern der Zuordnung "
        "in der Integration wird sie neu geschrieben.",
        "mode": "single",
        "trigger": [{"platform": "mqtt", "topic": f"{entry_uid}/event"}],
        "action": [{"choose": choose}],
    }


def merge_automations(existing: list[dict], entry_uid: str, new: list[dict]) -> list[dict]:
    """Alle Automationen dieses Moduls ersetzen, fremde Einträge unverändert lassen."""
    prefix = owned_prefix(entry_uid)
    kept = [item for item in existing if not str(item.get("id", "")).startswith(prefix)]
    return kept + new
