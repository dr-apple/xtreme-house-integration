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
    # ir: gespeicherter IR-Befehl der IR Bridge, wird gesendet
    "ir": ("toggle",),
    # ent: beliebige Entity (z. B. Tasmota-Rollladen), module = entity_id
    "ent": ("toggle", "open", "close", "stop", "half", "pos_step", "hold_open", "hold_close"),
}
# Dimmstufe: "step" ändert um diesen Anteil in Prozent
DIM_STEP_PCT = 10
# Tempo beim Halten: der Dimmer fährt den ganzen Bereich (0-255) in dieser Zeit (Sekunden)
DIM_HOLD_FULL_S = 10
# Kleinste Helligkeit (0-255) beim Dunklerdimmen, danach geht die Lampe aus. Sie ist auch der Wert, mit dem
# der Dimmer beim nächsten Einschalten wieder angeht
DIM_HOLD_MIN = 8
# Mindest-Haltezeit, danach wird auf die Meldung "lang" des Eingangs gewartet (ms)
DIM_HOLD_START_MS = 500
# So lange auf "lang" warten. Kommt nichts (Eingang meldet "lang" erst beim Loslassen), trotzdem starten (ms)
HOLD_LONG_WAIT_MS = 1000
# Kombi-Fenster der Eingangs-Firmware (300 ms) mit etwas Reserve für die Übertragung (s)
KOMBI_WINDOW_S = 0.35
# Ab dieser Helligkeit (Prozent) geht "step" runter, darunter hoch
DIM_HALF_PCT = 50
# Richtung bei dim_auto: Start unter dieser Helligkeit (0-255) hoch, sonst runter
DIM_AUTO_SPLIT = 127
DIM_ACTIONS = ("dim_up", "dim_down", "dim_auto")
# Rollladen: Doppel = auf 50 %, Dreifach = 10-%-Schritte (wie Licht), Lang = fahren, solange gehalten
COVER_HALF_POS = 50
COVER_POS_STEP = 10
HOLD_ACTIONS = ("hold_open", "hold_close")
# Laufen nur, solange der Taster gehalten wird. Kombi meldet kein Loslassen
HOLD_RUN_ACTIONS = (*DIM_ACTIONS, *HOLD_ACTIONS)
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
        if action in HOLD_RUN_ACTIONS:
            raise ValueError("Kombi kennt kein Halten")
        binding["channel"], binding["partner"] = min(channel, partner), max(channel, partner)
    return binding


def action_for(channel: int, kind: str, paired: bool = True) -> str:
    """Aktion für einen Eingangskanal und Zielart.

    Rollladen/Tor (rl): ungerade Kanäle = Auf (öffnen), gerade = Zu (schließen).
    Schalter (ch): umschalten. paired=False: Kanäle gehören nicht paarweise zusammen (IR-Befehle).
    """
    if kind == "rl" and paired:
        return "open" if channel % 2 else "close"
    return "toggle"


def trigger_id_for(binding: dict) -> str:
    """Auslöser-ID in der Automation. Bei Kombi mit beiden Tastern, sonst überschreiben sich Paare."""
    if binding["mode"] == "kombi":
        return f"ch{binding['channel']:02d}_{binding['partner']:02d}_kombi"
    return f"ch{binding['channel']:02d}_{binding['mode']}"


def kombi_trigger(entry_uid: str, a: int, b: int) -> dict:
    """MQTT-Auslöser für ein Taster-Paar. Ohne payload würde er bei jeder Geste feuern."""
    return {
        "platform": "mqtt",
        "topic": f"{entry_uid}/event",
        "value_template": (
            "{{ 'kombi' if value_json.event_type == 'kombi' "
            f"and value_json.ch == {a} and value_json.ch2 == {b} else 'nein' }}}}"
        ),
        "payload": "kombi",
    }


def branch_conditions(tid: str, trigger: dict) -> list[dict]:
    """Bedingungen eines Zweigs. Wird die Ereignis-Entität angelegt oder gelöscht (z. B. beim Wechsel der
    Eingangsart), fehlt der Zustand davor oder danach: das ist kein Tastendruck, der Auslöser meldet es trotzdem."""
    conditions = [{"condition": "trigger", "id": tid}]
    if "not_to" in trigger:
        conditions.append(
            {
                "condition": "template",
                "value_template": "{{ trigger.from_state is not none and trigger.to_state is not none }}",
            }
        )
    return conditions


def event_trigger(entity_id: str) -> dict:
    """Auslöser auf die Ereignis-Entität einer Geste.

    Nach einem Ausfall von Modul oder Broker kommt die Entität von "unavailable" mit ihrem alten
    Zeitstempel zurück. Das ist kein Tastendruck. "unknown" bleibt als Ausgangszustand erlaubt:
    so steht ein Taster vor seinem allerersten Druck.
    """
    return {
        "platform": "state",
        "entity_id": entity_id,
        "not_from": ["unavailable"],
        "not_to": ["unavailable", "unknown"],
    }


def multi_channels(bindings: list[dict]) -> set[int]:
    """Taster, bei denen "single" auf das Ereignis warten muss, weil noch eine andere Geste möglich ist."""
    out: set[int] = set()
    for b in bindings:
        if b["mode"] != "single":
            out.add(b["channel"])
            if b["mode"] == "kombi":
                out.add(b["partner"])
    return out


def hold_start(held: str, others: list[str], long_event: str | None = None) -> list[dict]:
    """Beginn jeder Halte-Aktion: kurze Haltezeit abwarten, dann muss der Taster noch gedrückt sein.

    others: Sensoren der übrigen Taster des Moduls. Wird einer davon innerhalb des Kombi-Fensters
    gedrückt, wertet die Firmware das als Kombi, dann darf die Halte-Aktion nicht starten.
    long_event: Ereignis "lang" des Tasters. Bis dahin zählt das Loslassen für die Firmware als Klick,
    die Halte-Aktion würde sonst zusätzlich zur Klick-Aktion laufen.
    """
    steps: list[dict] = []
    pressed = f"{{% set t = states['{held}'].last_changed %}}"
    if others:
        steps = [
            # Zweiter Taster des Paares: ein anderer wurde kurz vorher gedrückt
            {"variables": {"andere": list(others), "schon_an": "{{ andere | select('is_state', 'on') | list }}"}},
            {
                "condition": "template",
                "value_template": pressed
                + "{% set ns = namespace(ok=true) %}{% for e in schon_an %}"
                f"{{% if (t - states[e].last_changed).total_seconds() <= {KOMBI_WINDOW_S} %}}"
                "{% set ns.ok = false %}{% endif %}{% endfor %}{{ ns.ok }}",
            },
        ]
    steps += [
        # Erst nach kurzer Haltezeit starten, sonst löst jedes Antippen (und jeder Doppeldruck) aus
        {"delay": {"milliseconds": DIM_HOLD_START_MS}},
        {"condition": "state", "entity_id": held, "state": "on"},
    ]
    if others:
        # Erster Taster des Paares: ein anderer kam kurz danach (und ist vielleicht schon wieder los)
        steps.append(
            {
                "condition": "template",
                "value_template": pressed
                + "{% set ns = namespace(ok=true) %}{% for e in andere if e not in schon_an and states[e] %}"
                "{% set d = (states[e].last_changed - t).total_seconds() %}"
                f"{{% if (is_state(e, 'on') and d <= {KOMBI_WINDOW_S}) or (is_state(e, 'off') and d > 0) %}}"
                "{% set ns.ok = false %}{% endif %}{% endfor %}{{ ns.ok }}",
            }
        )
    if long_event:
        steps += [
            {
                "wait_template": f"{{% set lang = as_datetime(states('{long_event}'), none) %}}"
                f"{{{{ not is_state('{held}', 'on') or (lang is not none and lang > states['{held}'].last_changed) }}}}",
                "timeout": {"milliseconds": HOLD_LONG_WAIT_MS},
                "continue_on_timeout": True,
            },
            {"condition": "state", "entity_id": held, "state": "on"},
        ]
    return steps


def hold_dim(entity_id: str, held: str, action: str) -> list[dict]:
    """Dimmen, solange der Taster gehalten wird: der Dimmer fährt selbst, HA gibt nur Start und Stopp vor.

    Mit einzelnen Schritten aus HA hinge das Tempo davon ab, wie zügig HA gerade arbeitet.
    dim_auto: unter DIM_AUTO_SPLIT hoch, sonst runter. Die Richtung gilt bis zum Loslassen.
    """
    brightness = f"(state_attr('{entity_id}', 'brightness') | int(0))"
    # Eigener Name je Lampe: gleichzeitig laufende Halte-Aktionen teilen sich die Variablen
    name = entity_id.split(".", 1)[-1]
    rising, duration = f"heller_{name}", f"dauer_{name}"
    direction = f"{{{{ {brightness} < {DIM_AUTO_SPLIT} }}}}" if action == "dim_auto" else action == "dim_up"
    seconds = (
        f"((255 - {brightness}) if {rising} else ([{brightness} - {DIM_HOLD_MIN}, 0] | max)) * {DIM_HOLD_FULL_S} / 255"
    )
    target = {"entity_id": entity_id}
    steps = [
        {"variables": {rising: direction, duration: f"{{{{ ({seconds}) | round(2) }}}}"}},
        {
            "action": "light.turn_on",
            "target": target,
            "data": {
                "brightness": f"{{{{ 255 if {rising} else {DIM_HOLD_MIN} }}}}",
                "transition": f"{{{{ {duration} }}}}",
            },
        },
        {
            # Auch bei Ausfall des Eingangsmoduls (unavailable) stoppen
            "wait_template": f"{{{{ not is_state('{held}', 'on') }}}}",
            "timeout": {"seconds": f"{{{{ {duration} + 0.5 }}}}"},
            "continue_on_timeout": True,
        },
        {
            "choose": [
                {
                    # Losgelassen: auf der gerade gemeldeten Helligkeit stehen bleiben
                    "conditions": [
                        {"condition": "template", "value_template": "{{ wait.completed }}"},
                        {"condition": "state", "entity_id": entity_id, "state": "on"},
                    ],
                    "sequence": [
                        {
                            "action": "light.turn_on",
                            "target": target,
                            "data": {"brightness": f"{{{{ [{brightness}, 1] | max }}}}", "transition": 0},
                        }
                    ],
                },
                {
                    # Ganz unten angekommen und immer noch gehalten: aus
                    "conditions": [
                        {
                            "condition": "template",
                            "value_template": f"{{{{ not wait.completed and not {rising} }}}}",
                        }
                    ],
                    "sequence": [{"action": "light.turn_off", "target": target, "data": {"transition": 0}}],
                },
            ]
        },
    ]
    if action == "dim_down":
        # Eine ausgeschaltete Lampe würde sonst angehen
        return [{"if": [{"condition": "state", "entity_id": entity_id, "state": "on"}], "then": steps}]
    return steps


def join_holds(actions: list[dict], start: list[dict], holds: list[list[dict]]) -> list[dict]:
    """Aktionen eines Zweigs zusammensetzen. Mehrere Halte-Aktionen laufen gleichzeitig.

    Hintereinander käme das zweite Ziel erst nach dem Loslassen an die Reihe.
    """
    if not holds:
        return list(actions)
    if len(holds) == 1:
        return [*actions, *start, *holds[0]]
    return [*actions, *start, {"parallel": [{"sequence": h} for h in holds]}]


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
