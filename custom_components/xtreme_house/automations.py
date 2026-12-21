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


def build_module_automation(
    entry_uid: str, branches: list[dict], label: str, category_id: str | None = None
) -> dict:
    """Eine Automation für ein Eingangsmodul.

    Auslöser ist die Entität jedes genutzten Eingangs (kein MQTT-Topic). Je Auslöser-ID ein Zweig;
    mehrere Verknüpfungen am selben Eingang landen im selben Zweig.

    branches: [{"trigger_id": "ch13_single", "trigger": {"platform": "state", "entity_id": "...", ...},
                "trigger_alias": "Lautsprecher", "action_alias": "Lautsprecher umschalten",
                "actions": [{"service": "switch.toggle", "data": {"entity_id": "..."}}]}, ...]
    """
    triggers: dict[str, dict] = {}
    actions: dict[str, list[dict]] = {}
    aliases: dict[str, tuple[str | None, str | None]] = {}
    for branch in branches:
        tid = branch["trigger_id"]
        if tid not in triggers:
            trigger = {**branch["trigger"], "id": tid}
            if branch.get("trigger_alias"):
                trigger["alias"] = branch["trigger_alias"]
            triggers[tid] = trigger
            aliases[tid] = (None, branch.get("action_alias"))
        actions.setdefault(tid, []).extend(branch["actions"])
    choose = []
    for tid in triggers:
        branch_out: dict = {
            "conditions": [{"condition": "trigger", "id": tid}],
            "sequence": [{"action": a["service"], "data": a["data"]} for a in actions[tid]],
        }
        if aliases[tid][1]:
            branch_out["alias"] = aliases[tid][1]
        choose.append(branch_out)
    result = {
        "id": module_automation_id(entry_uid),
        "alias": f"xtreme house: {label}",
        "description": "Von der Integration xtreme house angelegt. Wird nur über den Dienst "
        "xtreme_house.sync_automations neu geschrieben.",
        "mode": "single",
        "trigger": list(triggers.values()),
        "action": [{"choose": choose}] if choose else [],
    }
    if category_id:
        result["category"] = category_id
    return result


def merge_automations(existing: list[dict], entry_uid: str, new: list[dict]) -> list[dict]:
    """Alle Automationen dieses Moduls ersetzen, fremde Einträge unverändert lassen."""
    prefix = owned_prefix(entry_uid)
    kept = [item for item in existing if not str(item.get("id", "")).startswith(prefix)]
    return kept + new
