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
