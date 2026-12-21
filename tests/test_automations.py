import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from automations import build_module_automation, merge_automations, module_automation_id  # noqa: E402


class TestAutomations(unittest.TestCase):
    def test_id_is_per_module(self):
        self.assertEqual(module_automation_id("xh16io"), "xtreme_house_xh16io_alle_kanaele")

    def test_one_branch_per_binding(self):
        a = build_module_automation(
            "xh16io",
            [
                {"channel": 13, "mode": "single", "actions": [{"service": "homeassistant.toggle", "data": {"entity_id": "switch.x"}}]},
                {"channel": 2, "mode": "single", "actions": [{"service": "lock.unlock", "data": {"entity_id": "lock.y"}}]},
            ],
            "Labor 16-Kanal Eingang",
        )
        self.assertEqual(a["trigger"][0]["topic"], "xh16io/event")
        choose = a["action"][0]["choose"]
        self.assertEqual(len(choose), 2)
        self.assertIn("trigger.payload_json.ch == 13", choose[0]["conditions"][0]["value_template"])
        self.assertIn("'single' }}", choose[0]["conditions"][0]["value_template"])
        self.assertEqual(choose[1]["sequence"][0]["service"], "lock.unlock")

    def test_merge_keeps_foreign_and_replaces_owned(self):
        existing = [
            {"id": "123", "alias": "fremd"},
            {"id": "xtreme_house_xh16io_alle_kanaele", "alias": "alt"},
            {"id": "xtreme_house_anderes_alle_kanaele", "alias": "anderes Modul"},
        ]
        new = [{"id": "xtreme_house_xh16io_alle_kanaele", "alias": "neu"}]
        ids = [m["id"] for m in merge_automations(existing, "xh16io", new)]
        self.assertEqual(ids, ["123", "xtreme_house_anderes_alle_kanaele", "xtreme_house_xh16io_alle_kanaele"])


if __name__ == "__main__":
    unittest.main()
