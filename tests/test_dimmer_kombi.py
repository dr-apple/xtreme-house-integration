import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from automations import normalize_trigger  # noqa: E402
from binding import (  # noqa: E402
    HOLD_RUN_ACTIONS,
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


if __name__ == "__main__":
    unittest.main()
