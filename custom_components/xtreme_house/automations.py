"""Automationen aus den Verknüpfungen bauen. Frei von Home-Assistant-Importen (testbar)."""

from __future__ import annotations

# Präfix aller Automationen, die die Integration verwaltet. Fremde Automationen bleiben unberührt.
AUTO_PREFIX = "xtreme_house_"


def owned_prefix(entry_uid: str) -> str:
    """Präfix der Automationen eines Eingangsmoduls."""
    return f"{AUTO_PREFIX}{entry_uid}_"


def automation_id(entry_uid: str, channel: int, mode: str) -> str:
    """Feste ID je Eingangskanal und Modus, damit Änderungen wiedergefunden werden."""
    return f"{owned_prefix(entry_uid)}ch{channel:02d}_{mode}"


def build_automation(
    entry_uid: str,
    channel: int,
    mode: str,
    actions: list[dict],
    label: str,
) -> dict:
    """Eine Automation: Taster-Ereignis -> Dienstaufrufe.

    actions: [{"service": "homeassistant.toggle", "data": {"entity_id": "switch.x"}}, ...]
    """
    return {
        "id": automation_id(entry_uid, channel, mode),
        "alias": f"xtreme house: {label}",
        "description": "Von der Integration xtreme house angelegt. Beim Speichern der Zuordnung "
        "in der Integration wird sie neu geschrieben.",
        "mode": "single",
        "trigger": [{"platform": "mqtt", "topic": f"{entry_uid}/event"}],
        "condition": [
            {
                "condition": "template",
                "value_template": "{{ trigger.payload_json.ch == "
                f"{channel} and trigger.payload_json.event_type == '{mode}' }}}}",
            }
        ],
        "action": [{"service": a["service"], "data": a["data"]} for a in actions],
    }


def merge_automations(existing: list[dict], entry_uid: str, new: list[dict]) -> list[dict]:
    """Alle Automationen dieses Moduls ersetzen, fremde Einträge unverändert lassen."""
    prefix = owned_prefix(entry_uid)
    kept = [item for item in existing if not str(item.get("id", "")).startswith(prefix)]
    return kept + new
