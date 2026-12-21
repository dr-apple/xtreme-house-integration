import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from automations import automation_id, build_automation, merge_automations  # noqa: E402


class TestAutomations(unittest.TestCase):
    def test_id_is_stable(self):
        self.assertEqual(automation_id("xh16io", 13, "single"), "xtreme_house_xh16io_ch13_single")

    def test_build_has_trigger_and_condition(self):
        a = build_automation(
            "xh16io", 13, "single",
            [{"service": "homeassistant.toggle", "data": {"entity_id": "switch.x"}}],
            "Taster 13 (single)",
        )
        self.assertEqual(a["trigger"][0]["topic"], "xh16io/event")
        self.assertIn("trigger.payload_json.ch == 13", a["condition"][0]["value_template"])
        self.assertIn("'single' }}", a["condition"][0]["value_template"])
        self.assertEqual(a["action"][0]["service"], "homeassistant.toggle")
        self.assertEqual(a["mode"], "single")

    def test_merge_keeps_foreign_and_replaces_owned(self):
        existing = [
            {"id": "123", "alias": "fremd"},
            {"id": "xtreme_house_xh16io_ch01_single", "alias": "alt"},
            {"id": "xtreme_house_anderes_ch02_single", "alias": "anderes Modul"},
        ]
        new = [{"id": "xtreme_house_xh16io_ch13_single", "alias": "neu"}]
        merged = merge_automations(existing, "xh16io", new)
        ids = [m["id"] for m in merged]
        self.assertEqual(ids, ["123", "xtreme_house_anderes_ch02_single", "xtreme_house_xh16io_ch13_single"])


if __name__ == "__main__":
    unittest.main()
