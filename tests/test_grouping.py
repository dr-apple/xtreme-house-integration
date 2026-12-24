"""Tests ohne Home Assistant: python3 -m unittest discover -s tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from grouping import channel_label, channel_name, entity_channel, group_devices  # noqa: E402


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


class ChannelNameTest(unittest.TestCase):
    def test_entity_channel(self):
        self.assertEqual(entity_channel("xh25_1_in_ch02_single"), "xh25_1_in_ch02")
        self.assertEqual(entity_channel("xh25_1_rl01"), "xh25_1_rl01")
        self.assertIsNone(entity_channel("xh25_1_rl01_power"))
        self.assertIsNone(entity_channel("xh25_1_in_hold"))

    def test_label(self):
        self.assertEqual(channel_label("Eingang 1 Doppel"), "Eingang 1")
        self.assertEqual(channel_label("Einzel"), "")
        self.assertEqual(channel_label(None), "")

    def test_name(self):
        # Ein Gerät je Kanal: Gerätename
        self.assertEqual(channel_name("xh16io_ch03_single", "Einzel", ["xh16io_ch03"], "Eingang 3"), "Eingang 3")
        # Zu-Seite eines Tores
        self.assertEqual(channel_name("xh16io_ch04_single", "Zu Einzel", ["xh16io_ch03"], "Tor"), "Tor Zu")
        self.assertEqual(channel_name("xh16io_ch04_single", "Zu Einzel", ["xh16io_ch03"], "Tor", False), "Tor")
        # xtreme house 2.5: mehrere Kanäle in einem Gerät
        self.assertEqual(channel_name("xh25_1_in_ch02_long", "Eingang 2 Lang", ["xh25_1"], "Bad"), "Eingang 2")
        self.assertEqual(channel_name("xh25_1_in_ch02", "Eingang 2", ["xh25_1_ch02"], "Licht"), "Eingang 2")
        self.assertEqual(channel_name("xh25_1_rl01", None, ["xh25_1"], "Bad"), "Bad")


if __name__ == "__main__":
    unittest.main()


class BindingTest(unittest.TestCase):
    def test_parse_event(self):
        from binding import parse_event

        self.assertEqual(parse_event('{"ch":3,"event_type":"double"}'), (3, "double"))
        self.assertEqual(parse_event('{"ch":16,"event_type":"triple"}'), (16, "triple"))
        self.assertIsNone(parse_event('{"ch":3,"event_type":"quad"}'))
        self.assertIsNone(parse_event("ch03:double"))
        self.assertIsNone(parse_event("foo"))

    def test_make_binding_rejects_wrong_action(self):
        from binding import make_binding

        with self.assertRaises(ValueError):
            make_binding(1, "single", "open", [{"module": "m", "channel": 2, "kind": "ch"}])
        ok = make_binding(1, "single", "toggle", [{"module": "m", "channel": 2, "kind": "ch"}])
        self.assertEqual(ok["action"], "toggle")

    def test_bindings_filter(self):
        from binding import bindings_for, make_binding

        b1 = make_binding(1, "single", "toggle", [{"module": "m", "channel": 2, "kind": "ch"}])
        b2 = make_binding(1, "long", "off", [{"module": "m", "channel": 2, "kind": "ch"}])
        self.assertEqual(bindings_for([b1, b2], 1, "single"), [b1])

    def test_suggest_by_name_and_room(self):
        from grouping import suggest_targets

        devices = [
            {"identifiers": ["relais16-kueche"], "name": "Küche", "area": "Küche", "manufacturer": "xtreme house"},
            {"identifiers": ["relais16-kueche_ch02"], "name": "Licht Küche", "area": "Küche", "manufacturer": "xtreme house"},
            {"identifiers": ["relais16-kueche_ch05"], "name": "Ventilator", "area": "Küche", "manufacturer": "xtreme house"},
            {"identifiers": ["dimmer16-flur"], "name": "Dimmer Flur", "area": "Flur", "manufacturer": "xtreme house"},
            {"identifiers": ["dimmer16-flur_ch01"], "name": "Licht Küche", "area": "Flur", "manufacturer": "xtreme house"},
        ]
        suggestions = suggest_targets("Licht Küche", "Küche", group_devices(devices))
        self.assertEqual(suggestions[0][0], "relais16-kueche")  # gleicher Name und Raum zuerst
        self.assertEqual(len(suggestions), 2)
