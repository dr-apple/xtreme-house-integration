import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from automations import build_module_automation, merge_automations, module_automation_id  # noqa: E402


def _single(channel: int, entity: str, actions: list[dict]) -> dict:
    return {
        "trigger_id": f"ch{channel:02d}_single",
        "trigger": {"platform": "state", "entity_id": entity, "from": "off", "to": "on"},
        "actions": actions,
    }


class TestAutomations(unittest.TestCase):
    def test_id_is_per_module(self):
        self.assertEqual(module_automation_id("xh16io"), "xtreme_house_xh16io_alle_kanaele")

    def test_one_branch_per_trigger_with_domain_service(self):
        a = build_module_automation(
            "xh16io",
            [
                _single(13, "binary_sensor.lautsprech", [{"service": "switch.toggle", "data": {"entity_id": "switch.lautsprecher"}}]),
                _single(2, "binary_sensor.rollladen", [{"service": "cover.close_cover", "data": {"entity_id": "cover.rollladen"}}]),
            ],
            "Labor 16-Kanal Eingang",
        )
        self.assertEqual(len(a["trigger"]), 2)
        self.assertEqual(a["trigger"][0]["entity_id"], "binary_sensor.lautsprech")
        self.assertEqual(a["trigger"][0]["id"], "ch13_single")
        choose = a["action"][0]["choose"]
        self.assertEqual(len(choose), 2)
        self.assertEqual(choose[0]["conditions"], [{"condition": "trigger", "id": "ch13_single"}])
        self.assertEqual(choose[0]["sequence"][0]["action"], "switch.toggle")
        self.assertEqual(choose[1]["sequence"][0]["action"], "cover.close_cover")

    def test_actions_of_same_trigger_share_one_branch(self):
        a = build_module_automation(
            "xh16io",
            [
                _single(13, "binary_sensor.lautsprech", [{"service": "switch.toggle", "data": {"entity_id": "switch.a"}}]),
                _single(13, "binary_sensor.lautsprech", [{"service": "light.toggle", "data": {"entity_id": "light.b"}}]),
            ],
            "Labor",
        )
        self.assertEqual(len(a["trigger"]), 1)
        choose = a["action"][0]["choose"]
        self.assertEqual(len(choose), 1)
        self.assertEqual([s["action"] for s in choose[0]["sequence"]], ["switch.toggle", "light.toggle"])


    def test_aliases_and_category(self):
        a = build_module_automation(
            "xh16io",
            [
                {
                    "trigger_id": "ch13_single",
                    "trigger": {"platform": "state", "entity_id": "binary_sensor.lautsprech", "from": "off", "to": "on"},
                    "trigger_alias": "Lautsprecher",
                    "action_alias": "Lautsprecher umschalten",
                    "actions": [{"service": "switch.toggle", "data": {"entity_id": "switch.lautsprecher"}}],
                }
            ],
            "Labor",
            category_id="cat-1",
        )
        self.assertEqual(a["trigger"][0]["alias"], "Lautsprecher")
        self.assertEqual(a["action"][0]["choose"][0]["alias"], "Lautsprecher umschalten")
        self.assertEqual(a["category"], "cat-1")

    def test_no_mqtt_trigger(self):
        a = build_module_automation("xh16io", [], "Labor")
        self.assertTrue(all(t.get("platform") != "mqtt" for t in a["trigger"]))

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
