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
        "mode": "parallel",
        "max": 10,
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


import copy


def fingerprint(obj: object) -> str:
    """Kennung eines Auslösers oder Zweigs, um zu erkennen, ob er seit dem Schreiben geändert wurde."""
    import hashlib
    import json

    return hashlib.sha1(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _branch_id(branch: dict) -> str | None:
    """Auslöser-ID eines Zweigs (aus seiner Bedingung)."""
    for cond in branch.get("conditions", []):
        if cond.get("condition") == "trigger":
            tid = cond.get("id")
            # Home Assistant speichert Nutzer-Verknüpfungen manchmal als Liste mit einer ID
            if isinstance(tid, list):
                return str(tid[0]) if len(tid) == 1 else None
            return tid
    return None


def normalize_trigger(trigger: dict | None) -> dict | None:
    """Auslöser in die Form bringen, die Home Assistant speichert (trigger/platform, Entität als Liste)."""
    if trigger is None:
        return None
    entity = trigger.get("entity_id")
    out = {
        "id": trigger.get("id"),
        "alias": trigger.get("alias"),
        "kind": trigger.get("trigger", trigger.get("platform")),
        "from": trigger.get("from"),
        "to": trigger.get("to"),
        "not_from": trigger.get("not_from"),
        "not_to": trigger.get("not_to"),
        "topic": trigger.get("topic"),
        "payload": trigger.get("payload"),
        "value_template": trigger.get("value_template"),
        "entity_id": None if entity is None else sorted([entity] if isinstance(entity, str) else list(entity)),
    }
    return {k: v for k, v in out.items() if v is not None}


def _decide(current, written_fp, expected, label: str, tid: str, conflicts: list[str], norm=lambda x: x):
    """Was mit einem einzelnen Teil (Auslöser oder Zweig) geschehen soll.

    Returns (Ergebnis-Objekt oder None, neuer Fingerabdruck oder None).
    """
    if current is None:
        # Nicht vorhanden: anlegen, nur wenn wir es noch nie geschrieben haben
        if expected is None or written_fp is not None:
            return None, None
        return copy.deepcopy(expected), fingerprint(norm(expected))
    if written_fp is None:
        # Nicht von uns geschrieben: unberührt lassen
        if expected is not None and fingerprint(norm(expected)) != fingerprint(norm(current)):
            conflicts.append(f"{tid}: {label} wurde von dir angelegt und bleibt unverändert.")
        return current, None
    if fingerprint(norm(current)) == written_fp:
        # Unverändert seit dem letzten Schreiben: durch den neuen Stand ersetzen (oder entfernen)
        if expected is None:
            return None, None
        return copy.deepcopy(expected), fingerprint(norm(expected))
    # Von dir geändert: deine Version behalten
    if expected is not None and fingerprint(norm(expected)) != fingerprint(norm(current)):
        conflicts.append(f"{tid}: {label} wurde von dir geändert und bleibt unverändert.")
    return current, written_fp


def plan_module_automation(
    existing: list[dict],
    entry_uid: str,
    expected: dict[str, tuple[dict, dict]],
    written: dict[str, dict],
    label: str,
    category_id: str | None = None,
    force: bool = False,
) -> tuple[list[dict], dict[str, dict], list[str]]:
    """Die Automation des Moduls fortschreiben, ohne eigene Änderungen zu überschreiben.

    expected: {trigger_id: (auslöser, zweig)} aus den Verknüpfungen.
    written: {trigger_id: {"t": fingerprint, "b": fingerprint}} aus dem letzten Schreiben.
    force: True bei der Testbelegung. Dann gilt jeder heute vorhandene Teil als von uns geschrieben
    und wird durch den neuen Stand ersetzt, der gespeicherte Stand wird ignoriert.
    Returns: (neue automations-Liste, neuer written-Stand, Hinweise für den Nutzer).
    """
    module_id = module_automation_id(entry_uid)
    cur = next((a for a in existing if a.get("id") == module_id), None)
    cur_triggers = list((cur or {}).get("triggers", (cur or {}).get("trigger", [])))
    cur_choose: list[dict] = []
    for act in (cur or {}).get("actions", (cur or {}).get("action", [])):
        cur_choose.extend(act.get("choose", []))
    trig_by_id = {t["id"]: t for t in cur_triggers if "id" in t}
    branch_by_id = {b_id: b for b in cur_choose if (b_id := _branch_id(b))}

    ids = list(trig_by_id)
    for tid in list(expected) + list(written) + list(branch_by_id):
        if tid not in ids:
            ids.append(tid)

    conflicts: list[str] = []
    new_written: dict[str, dict] = {}
    out_triggers: list[dict] = []
    out_branches: list[dict] = []
    for tid in ids:
        exp_t, exp_b = expected.get(tid, (None, None))
        w = written.get(tid, {})
        if force:
            w = {
                "t": fingerprint(normalize_trigger(trig_by_id[tid])) if tid in trig_by_id else None,
                "b": fingerprint(branch_by_id[tid]) if tid in branch_by_id else None,
            }
        t, t_fp = _decide(trig_by_id.get(tid), w.get("t"), exp_t, "Auslöser", tid, conflicts, normalize_trigger)
        b, b_fp = _decide(branch_by_id.get(tid), w.get("b"), exp_b, "Aktion", tid, conflicts)
        if t is not None:
            out_triggers.append(t)
        if b is not None:
            out_branches.append(b)
        if t_fp is not None or b_fp is not None:
            new_written[tid] = {"t": t_fp, "b": b_fp}

    if not out_triggers and not out_branches:
        return [a for a in existing if a is not cur], {}, conflicts
    if cur is None:
        result = {
            "id": module_id,
            "alias": f"xtreme house: {label}",
            "description": "Von der Integration xtreme house angelegt. Wird über den Dienst "
            "xtreme_house.sync_automations ergänzt; eigene Änderungen bleiben erhalten.",
            "mode": "parallel",
        "max": 10,
        }
        if category_id:
            result["category"] = category_id
    else:
        result = dict(cur)
        # Modus bei jedem Sync setzen, auch bei bestehenden Automationen (sonst bleibt "single")
        result["mode"] = "parallel"
        result["max"] = 10
    # Home Assistant erlaubt nur eine Schreibweise: triggers/actions (nie trigger/action daneben)
    result.pop("trigger", None)
    result.pop("action", None)
    result["triggers"] = out_triggers
    result["actions"] = [{"choose": out_branches}] if out_branches else []
    merged = [result if a is cur else a for a in existing] if cur is not None else existing + [result]
    return merged, new_written, conflicts


def rename_in_module(
    existing: list[dict], entry_uid: str, written: dict[str, dict], renames: dict[str, str]
) -> tuple[list[dict], dict[str, dict]]:
    """Entity-IDs in der Automation eines Moduls ersetzen, sonst nichts.

    Unveränderte Teile gelten danach weiter als von uns geschrieben, eigene Änderungen weiter als eigene.
    Returns: (neue automations-Liste, neuer written-Stand).
    """
    from .naming import replace_ids

    module_id = module_automation_id(entry_uid)
    cur = next((a for a in existing if a.get("id") == module_id), None)
    if cur is None:
        return existing, written
    new = replace_ids(cur, renames)

    def _prints(auto: dict) -> tuple[dict, dict]:
        triggers = {t["id"]: fingerprint(normalize_trigger(t)) for t in auto.get("triggers", auto.get("trigger", [])) if "id" in t}
        choose = [b for act in auto.get("actions", auto.get("action", [])) for b in act.get("choose", [])]
        return triggers, {tid: fingerprint(b) for b in choose if (tid := _branch_id(b))}

    (old_t, old_b), (new_t, new_b) = _prints(cur), _prints(new)
    result = {}
    for tid, state in written.items():
        t, b = state.get("t"), state.get("b")
        result[tid] = {
            "t": new_t[tid] if t is not None and old_t.get(tid) == t else t,
            "b": new_b[tid] if b is not None and old_b.get(tid) == b else b,
        }
    return [new if a is cur else a for a in existing], result
