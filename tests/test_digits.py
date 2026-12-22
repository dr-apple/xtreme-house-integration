"""Zahlen im Namen zählen nicht als Namensbezug: python3 -m unittest discover -s tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from grouping import Channel, Module, suggest_targets  # noqa: E402


class DigitMatchTest(unittest.TestCase):
    def test_number_alone_does_not_suggest(self):
        mod = Module("relais", "Relais", None, None, [Channel(1, "Rollladen 1", None, "rl")])
        self.assertEqual(suggest_targets("Testlampe 1", None, [mod]), [])

    def test_name_still_matches(self):
        mod = Module("relais", "Relais", None, None, [Channel(1, "Rollladen 1", None, "rl")])
        self.assertEqual(len(suggest_targets("Rollladen 1 Zu", None, [mod])), 1)


if __name__ == "__main__":
    unittest.main()
