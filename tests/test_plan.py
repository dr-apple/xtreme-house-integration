import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from automations import fingerprint, module_automation_id, normalize_trigger, plan_module_automation  # noqa: E402

UID = "xh16io"
MID = module_automation_id(UID)


def exp(tid, entity, service_entity):
    trigger = {"platform": "state", "entity_id": entity, "id": tid}
    branch = {
        "conditions": [{"condition": "trigger", "id": tid}],
        "sequence": [{"action": "switch.toggle", "data": {"entity_id": service_entity}}],
        "alias": "Lautsprecher umschalten",
    }
    return {tid: (trigger, branch)}


def written_from(expected):
    return {tid: {"t": fingerprint(normalize_trigger(t)), "b": fingerprint(b)} for tid, (t, b) in expected.items()}


def _bid(branch):
    return branch["conditions"][0]["id"]


class TestPlan(unittest.TestCase):
    def test_fresh_creates_automation(self):
        e = exp("ch13_single", "binary_sensor.lautsprech", "switch.lautsprecher")
        out, w, conf = plan_module_automation([], UID, e, {}, "Eingang", "cat1")
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["id"], MID)
        self.assertEqual(out[0]["category"], "cat1")
        self.assertEqual(out[0]["trigger"][0]["id"], "ch13_single")
        self.assertEqual(conf, [])
        self.assertEqual(w, written_from(e))

    def test_resync_unchanged_is_stable(self):
        e = exp("ch13_single", "binary_sensor.lautsprech", "switch.lautsprecher")
        out, w, _ = plan_module_automation([], UID, e, {}, "Eingang")
        out2, _, conf = plan_module_automation(out, UID, e, w, "Eingang")
        self.assertEqual(out2, out)
        self.assertEqual(conf, [])

    def test_user_edit_is_kept_and_reported(self):
        e = exp("ch13_single", "binary_sensor.lautsprech", "switch.lautsprecher")
        out, w, _ = plan_module_automation([], UID, e, {}, "Eingang")
        out[0]["action"][0]["choose"][0]["sequence"][0]["data"]["entity_id"] = "switch.anderer"
        out2, _, conf = plan_module_automation(out, UID, e, w, "Eingang")
        self.assertEqual(out2[0]["action"][0]["choose"][0]["sequence"][0]["data"]["entity_id"], "switch.anderer")
        self.assertTrue(any("ch13_single" in c for c in conf))

    def test_mode_change_replaces_untouched_trigger(self):
        old = exp("ch13_single", "binary_sensor.lautsprech", "switch.lautsprecher")
        out, w, _ = plan_module_automation([], UID, old, {}, "Eingang")
        new = exp("ch13_single", "event.lautsprech_einzel", "switch.lautsprecher")
        out2, _, conf = plan_module_automation(out, UID, new, w, "Eingang")
        self.assertEqual(out2[0]["trigger"][0]["entity_id"], "event.lautsprech_einzel")
        self.assertEqual(conf, [])

    def test_user_added_parts_are_kept(self):
        e = exp("ch13_single", "binary_sensor.lautsprech", "switch.lautsprecher")
        out, w, _ = plan_module_automation([], UID, e, {}, "Eingang")
        out[0]["trigger"].append({"trigger": "state", "entity_id": ["event.lang"], "id": "generated-x"})
        out[0]["action"][0]["choose"].append({"conditions": [{"condition": "trigger", "id": "generated-x"}], "sequence": []})
        out2, _, conf = plan_module_automation(out, UID, e, w, "Eingang")
        self.assertTrue(any(t["id"] == "generated-x" for t in out2[0]["trigger"]))
        self.assertTrue(any(_bid(b) == "generated-x" for b in out2[0]["action"][0]["choose"]))
        self.assertEqual(conf, [])

    def test_removed_binding_removes_untouched_parts(self):
        e = exp("ch13_single", "binary_sensor.lautsprech", "switch.lautsprecher")
        out, w, _ = plan_module_automation([], UID, e, {}, "Eingang")
        out2, w2, _ = plan_module_automation(out, UID, {}, w, "Eingang")
        self.assertEqual(out2, [])
        self.assertEqual(w2, {})

    def test_deleted_by_user_is_not_readded(self):
        e = exp("ch13_single", "binary_sensor.lautsprech", "switch.lautsprecher")
        _, w, _ = plan_module_automation([], UID, e, {}, "Eingang")
        out2, _, _ = plan_module_automation([], UID, e, w, "Eingang")
        self.assertEqual(out2, [])


    def test_stored_home_assistant_form_is_not_a_user_edit(self):
        """Home Assistant speichert trigger: state und entity_id als Liste; das ist keine Änderung."""
        e = exp("ch13_single", "binary_sensor.lautsprech", "switch.lautsprecher")
        out, w, _ = plan_module_automation([], UID, e, {}, "Eingang")
        stored = dict(out[0])
        stored["trigger"] = [
            {"entity_id": ["binary_sensor.lautsprech"], "id": "ch13_single", "trigger": "state"}
        ]
        stored["action"] = out[0]["action"]
        out2, _, conf = plan_module_automation([stored], UID, e, w, "Eingang")
        self.assertEqual(conf, [])
        self.assertEqual(out2[0]["trigger"][0]["entity_id"], "binary_sensor.lautsprech")


if __name__ == "__main__":
    unittest.main()
