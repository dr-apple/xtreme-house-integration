import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from automations import normalize_trigger, plan_module_automation  # noqa: E402
from binding import (  # noqa: E402
    HOLD_RUN_ACTIONS,
    event_trigger,
    hold_dim,
    hold_start,
    join_holds,
    kombi_trigger,
    make_binding,
    multi_channels,
    trigger_id_for,
)
from grouping import group_devices, real_channels, refresh_kinds  # noqa: E402

MAKER = "xtreme house"
SHUTTER = [{"module": "m", "channel": 1, "kind": "rl"}]


def modules():
    return group_devices(
        [
            {"identifiers": ["xhdc_1"], "name": "Dimmer", "model": "DC-Dimmer 16 Kanal (D1 mini)", "manufacturer": MAKER},
            {"identifiers": ["xhdc_1_ch01"], "name": "Lampe", "model": "DC-Dimmer Kanal", "manufacturer": MAKER},
            {"identifiers": ["relais16_ch02"], "name": "Pumpe", "model": "16-Kanal Relais", "manufacturer": MAKER},
            {"identifiers": ["relais16_rl03"], "name": "Rollladen", "model": "16-Kanal Relais", "manufacturer": MAKER},
        ]
    )


class DimmerTest(unittest.TestCase):
    def test_kinds(self):
        kinds = {(m.key, c.number): c.kind for m in modules() for c in m.channels}
        self.assertEqual(kinds, {("xhdc_1", 1): "dm", ("relais16", 2): "ch", ("relais16", 3): "rl"})

    def test_old_bindings_become_dimmer(self):
        old = [
            make_binding(1, "single", "toggle", [{"module": "xhdc_1", "channel": 1, "kind": "ch"}]),
            make_binding(2, "single", "toggle", [{"module": "relais16", "channel": 2, "kind": "ch"}]),
        ]
        self.assertEqual([b["targets"][0]["kind"] for b in refresh_kinds(old, modules())], ["dm", "ch"])
        self.assertEqual(old[0]["targets"][0]["kind"], "ch")


class RuntimeOnlyDeviceTest(unittest.TestCase):
    def test_runtime_device_is_no_shutter(self):
        idents = ["relais16", "relais16_ch15", "relais16_rl15", "relais16_rl01"]
        self.assertEqual(real_channels(idents, {"relais16_rl01"}), ["relais16", "relais16_ch15", "relais16_rl01"])


class KombiTest(unittest.TestCase):
    def test_pairs_have_own_ids(self):
        ids = {trigger_id_for(make_binding(1, "kombi", "stop", SHUTTER, p)) for p in (2, 3)}
        self.assertEqual(ids, {"ch01_02_kombi", "ch01_03_kombi"})
        self.assertEqual(trigger_id_for(make_binding(1, "double", "stop", SHUTTER)), "ch01_double")

    def test_trigger_only_fires_for_pair(self):
        trigger = kombi_trigger("xh16io", 1, 2)
        self.assertEqual(trigger["topic"], "xh16io/event")
        self.assertEqual(trigger["payload"], "kombi")
        try:
            from jinja2 import Template
        except ImportError:
            self.skipTest("jinja2 fehlt")
        render = lambda **v: Template(trigger["value_template"]).render(value_json=v)
        self.assertEqual(render(event_type="kombi", ch=1, ch2=2), "kombi")
        self.assertNotEqual(render(event_type="kombi", ch=1, ch2=3), "kombi")
        self.assertNotEqual(render(event_type="single", ch=1), "kombi")

    def test_both_buttons_wait_for_gesture(self):
        self.assertEqual(multi_channels([make_binding(4, "kombi", "stop", SHUTTER, 2)]), {2, 4})

    def test_hold_actions_rejected(self):
        for action in HOLD_RUN_ACTIONS:
            kind = "dm" if action.startswith("dim") else "rl"
            with self.assertRaises(ValueError):
                make_binding(1, "kombi", action, [{"module": "m", "channel": 1, "kind": kind}], 2)

    def test_changed_trigger_is_noticed(self):
        a, b = (normalize_trigger(kombi_trigger("xh16io", 1, p)) for p in (2, 3))
        self.assertNotEqual(a, b)


class HoldTest(unittest.TestCase):
    def test_start_without_others(self):
        self.assertEqual(len(hold_start("binary_sensor.a", [])), 2)

    def _starts(self, before, after):
        """Beide Bedingungen auswerten. before/after: Taster b als (Zustand, Zeit) zu Beginn und nach 500 ms."""
        try:
            from jinja2 import Environment
        except ImportError:
            self.skipTest("jinja2 fehlt")
        from datetime import datetime, timedelta
        from types import SimpleNamespace

        t0 = datetime(2026, 1, 1)
        steps = hold_start("a", ["b"])
        checks = [x["value_template"] for x in steps if x.get("condition") == "template"]
        already = ["b"] if before[0] == "on" else []
        for template, (state, at) in zip(checks, (before, after), strict=True):
            states = {
                "a": SimpleNamespace(state="on", last_changed=t0),
                "b": SimpleNamespace(state=state, last_changed=t0 + timedelta(seconds=at)),
            }
            text = Environment().from_string(template).render(
                states=states, andere=["b"], schon_an=already, is_state=lambda e, s: states[e].state == s
            )
            if text != "True":
                return False
        return True

    def test_kombi_blocks_hold(self):
        self.assertTrue(self._starts(("off", -60), ("off", -60)))  # allein gehalten
        self.assertFalse(self._starts(("on", -0.1), ("on", -0.1)))  # b kurz vorher
        self.assertFalse(self._starts(("off", -60), ("on", 0.2)))  # b kurz danach
        self.assertFalse(self._starts(("off", -60), ("off", 0.4)))  # b kurz danach, schon losgelassen
        self.assertTrue(self._starts(("on", -5), ("on", -5)))  # b wird schon lange gehalten
        self.assertTrue(self._starts(("on", -5), ("off", 0.3)))  # b war lange gehalten, jetzt los
        self.assertTrue(self._starts(("off", -60), ("on", 0.45)))  # b erst nach dem Kombi-Fenster

    def test_several_holds_run_in_parallel(self):
        start, a, b = [{"delay": 0}], [{"delay": 1}], [{"delay": 2}]
        self.assertEqual(join_holds([{"action": "x"}], [], []), [{"action": "x"}])
        self.assertEqual(join_holds([], start, [a]), start + a)
        self.assertEqual(
            join_holds([{"action": "x"}], start, [a, b]),
            [{"action": "x"}, *start, {"parallel": [{"sequence": a}, {"sequence": b}]}],
        )


class HoldDimTest(unittest.TestCase):
    def _dim(self, action, start):
        """Ablauf bis zum Ende durchspielen, Taster bleibt gedrückt. Gibt den Verlauf der Helligkeit zurück."""
        try:
            from jinja2.nativetypes import NativeEnvironment
        except ImportError:
            self.skipTest("jinja2 fehlt")
        light = {"b": start}
        names = {}

        def render(value):
            if not isinstance(value, str):
                return value
            return NativeEnvironment().from_string(value).render(state_attr=lambda e, a: light["b"] or None, **names)

        course = [start]
        for part in hold_dim("light.x", "binary_sensor.a", action):
            if "variables" in part:
                names.update({k: render(v) for k, v in part["variables"].items()})
                continue
            loop = part["repeat"]
            while render(loop["while"][1]["value_template"]) is True:
                self.assertLess(len(course), 60, course)
                step = render(loop["sequence"][0]["data"]["brightness_step_pct"])
                light["b"] = min(255, max(0, light["b"] + round(step * 2.55)))
                course.append(light["b"])
        return course

    def test_auto_keeps_direction(self):
        for start, end in ((0, 255), (51, 255), (126, 255), (127, 0), (153, 0), (255, 0)):
            course = self._dim("dim_auto", start)
            self.assertEqual(course[-1], end)
            self.assertEqual(course, sorted(course, reverse=end == 0))

    def test_each_light_has_own_direction(self):
        """Gleichzeitige Abläufe teilen sich in HA die Variablen, gleiche Namen würden sich überschreiben."""
        names = {n for e in ("light.a", "light.b") for n in hold_dim(e, "binary_sensor.a", "dim_auto")[0]["variables"]}
        self.assertEqual(len(names), 2)

    def test_fixed_directions(self):
        self.assertEqual(self._dim("dim_up", 200)[-1], 255)
        self.assertEqual(self._dim("dim_down", 50)[-1], 0)


class EventTriggerTest(unittest.TestCase):
    def test_return_from_outage_is_no_press(self):
        trigger = event_trigger("event.a")
        self.assertEqual(trigger["not_from"], ["unavailable"])
        self.assertIn("unavailable", trigger["not_to"])

    def test_sync_replaces_old_trigger(self):
        old = {"platform": "state", "entity_id": "event.a", "id": "ch01_double"}
        new = {**event_trigger("event.a"), "id": "ch01_double"}
        branch = {"conditions": [{"condition": "trigger", "id": "ch01_double"}], "sequence": [], "alias": "x"}
        first, written, _ = plan_module_automation([], "m", {"ch01_double": (old, branch)}, {}, "M")
        merged, _, conflicts = plan_module_automation(first, "m", {"ch01_double": (new, branch)}, written, "M")
        self.assertEqual(conflicts, [])
        self.assertEqual(merged[0]["triggers"], [new])

    def test_old_fingerprint_stays_valid(self):
        """Der neue Vergleich darf Auslöser aus älteren Versionen nicht als geändert ansehen."""
        old = normalize_trigger({"platform": "state", "entity_id": "event.a", "id": "x"})
        self.assertEqual(old, {"id": "x", "kind": "state", "entity_id": ["event.a"]})


if __name__ == "__main__":
    unittest.main()
