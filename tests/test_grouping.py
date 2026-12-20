"""Tests ohne Home Assistant: python3 -m unittest discover -s tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from grouping import group_devices  # noqa: E402


class GroupingTest(unittest.TestCase):
    def test_relay_module_with_channels(self):
        devices = [
            {"identifiers": ["relais16-kueche"], "name": "Küche Relais", "area": "Küche",
             "model": "16-Kanal Relais", "manufacturer": "xtreme house"},
            {"identifiers": ["relais16-kueche_ch02"], "name": "Licht", "area": "Küche",
             "manufacturer": "xtreme house"},
            {"identifiers": ["relais16-kueche_rl01"], "name": "Rollladen", "area": "Küche",
             "manufacturer": "xtreme house"},
        ]
        modules = group_devices(devices)
        self.assertEqual(len(modules), 1)
        m = modules[0]
        self.assertEqual((m.key, m.name, m.area, m.model), ("relais16-kueche", "Küche Relais", "Küche", "16-Kanal Relais"))
        self.assertEqual([(c.number, c.name, c.kind) for c in m.channels],
                         [(1, "Rollladen", "rl"), (2, "Licht", "ch")])

    def test_other_manufacturers_are_ignored(self):
        devices = [{"identifiers": ["zigbee2mqtt_x"], "name": "Lampe", "manufacturer": "IKEA"}]
        self.assertEqual(group_devices(devices), [])

    def test_two_modules_stay_apart(self):
        devices = [
            {"identifiers": ["relais16"], "name": "16 Kanal Relais", "manufacturer": "xtreme house"},
            {"identifiers": ["relais16-labor"], "name": "Labor", "manufacturer": "xtreme house"},
            {"identifiers": ["relais16-labor_ch01"], "name": "Werkbank", "manufacturer": "xtreme house"},
        ]
        keys = [m.key for m in group_devices(devices)]
        self.assertEqual(keys, ["relais16", "relais16-labor"])


if __name__ == "__main__":
    unittest.main()
