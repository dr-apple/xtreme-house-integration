import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from automations import module_automation_id, plan_module_automation  # noqa: E402


def _branch(tid, action):
    return {"conditions": [{"condition": "trigger", "id": tid}], "sequence": [action], "alias": tid}


class ForceTest(unittest.TestCase):
    def setUp(self):
        self.uid = "xh16io"
        self.tid = "ch09_double"
        self.trig = {"platform": "state", "entity_id": "event.x_doppel", "id": self.tid}
        self.old = _branch(self.tid, {"action": "light.toggle"})
        self.new = _branch(self.tid, {"action": "light.turn_on"})
        self.existing = [{"id": module_automation_id(self.uid), "alias": "x", "mode": "parallel", "triggers": [self.trig], "actions": [{"choose": [self.old]}]}]
        self.expected = {self.tid: (self.trig, self.new)}

    def test_without_force_user_version_is_kept(self):
        # Ohne Speicherstand gilt der Zweig als von dir angelegt und bleibt stehen
        out, _, _ = plan_module_automation(self.existing, self.uid, self.expected, {}, "x")
        self.assertEqual(out[0]["actions"][0]["choose"][0], self.old)

    def test_force_replaces_existing_branch(self):
        out, _, _ = plan_module_automation(self.existing, self.uid, self.expected, {}, "x", force=True)
        self.assertEqual(out[0]["actions"][0]["choose"][0], self.new)

    def test_force_recreates_missing_automation(self):
        out, _, _ = plan_module_automation([], self.uid, self.expected, {self.tid: {"t": "a", "b": "b"}}, "x", force=True)
        self.assertEqual(out[0]["actions"][0]["choose"][0], self.new)


if __name__ == "__main__":
    unittest.main()
