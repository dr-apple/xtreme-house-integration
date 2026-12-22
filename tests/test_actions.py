import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from binding import action_for, make_binding  # noqa: E402


class ActionForTests(unittest.TestCase):
    def test_odd_roller_channel_opens(self):
        self.assertEqual(action_for(3, "rl"), "open")

    def test_even_roller_channel_closes(self):
        self.assertEqual(action_for(4, "rl"), "close")

    def test_switch_toggles(self):
        self.assertEqual(action_for(7, "ch"), "toggle")
        self.assertEqual(action_for(8, "ch"), "toggle")

    def test_dimmer_channel_accepts_dim_actions(self):
        binding = make_binding(1, "single", "step", [{"module": "d", "channel": 1, "kind": "dm"}])
        self.assertEqual(binding["action"], "step")

    def test_dimmer_channel_accepts_auto_direction(self):
        binding = make_binding(1, "long", "dim_auto", [{"module": "d", "channel": 1, "kind": "dm"}])
        self.assertEqual(binding["action"], "dim_auto")

    def test_dimmer_channel_rejects_roller_action(self):
        with self.assertRaises(ValueError):
            make_binding(1, "single", "open", [{"module": "d", "channel": 1, "kind": "dm"}])

    def test_generated_binding_is_valid(self):
        binding = make_binding(4, "single", action_for(4, "rl"), [{"module": "m", "channel": 3, "kind": "rl"}])
        self.assertEqual(binding["action"], "close")


if __name__ == "__main__":
    unittest.main()


class RollladenActionsTest(unittest.TestCase):
    def test_rl_accepts_gesture_actions(self):
        from binding import make_binding

        for action in ("half", "pos_step", "hold_open", "hold_close"):
            b = make_binding(3, "double", action, [{"module": "m", "channel": 2, "kind": "rl"}])
            self.assertEqual(b["action"], action)

    def test_switch_rejects_gesture_actions(self):
        from binding import make_binding

        with self.assertRaises(ValueError):
            make_binding(3, "double", "half", [{"module": "m", "channel": 2, "kind": "ch"}])


class KombiAndEntityTest(unittest.TestCase):
    def test_kombi_sorts_pair(self):
        from binding import make_binding

        b = make_binding(16, "kombi", "stop", [{"module": "cover.x", "channel": 0, "kind": "ent"}], partner=15)
        self.assertEqual((b["channel"], b["partner"]), (15, 16))

    def test_kombi_needs_partner(self):
        from binding import make_binding

        with self.assertRaises(ValueError):
            make_binding(15, "kombi", "stop", [{"module": "cover.x", "channel": 0, "kind": "ent"}])

    def test_ent_accepts_cover_actions(self):
        from binding import make_binding

        b = make_binding(1, "double", "half", [{"module": "cover.kinderzimmer_rollladen", "channel": 0, "kind": "ent"}])
        self.assertEqual(b["action"], "half")
