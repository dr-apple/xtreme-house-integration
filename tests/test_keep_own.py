"""Eigene Teile in der Automation eines Moduls überstehen den Abgleich. Start: python3 tests/test_keep_own.py"""

import copy
import importlib.util
import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent / "custom_components" / "xtreme_house"
pkg = types.ModuleType("xh")
pkg.__path__ = [str(ROOT)]
sys.modules["xh"] = pkg


def _load(name):
    spec = importlib.util.spec_from_file_location(f"xh.{name}", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"xh.{name}"] = module
    spec.loader.exec_module(module)
    return module


naming, auto = _load("naming"), _load("automations")
MY_ACTION = {"action": "light.turn_on", "target": {"entity_id": "light.meine"}}


def part(tid, target="light.a"):
    return (
        {"trigger": "state", "entity_id": [f"event.{tid}"], "id": tid},
        {"conditions": [{"condition": "trigger", "id": tid}], "sequence": [{"action": "light.toggle", "data": {"entity_id": target}}]},
    )


def expected(*tids, target="light.a"):
    return {tid: part(tid, target) for tid in tids}


def sync(existing, exp, written, force=False):
    return auto.plan_module_automation(copy.deepcopy(existing), "m", exp, written, "Test", None, force)


class KeepOwn(unittest.TestCase):
    def setUp(self):
        self.list, self.written, _ = sync([], expected("ch01_single", "ch02_single"), {})
        self.auto = self.list[0]
        self.choose = self.auto["actions"][0]["choose"]

    def again(self, exp=None, written=None):
        out, written, notes = sync(self.list, exp or expected("ch01_single", "ch02_single"), written or self.written)
        return out, written, notes

    def test_nothing_to_do_changes_nothing(self):
        own_branch = {"conditions": [{"condition": "sun", "after": "sunset"}], "sequence": [MY_ACTION]}
        self.choose.insert(0, own_branch)
        self.choose.append({"conditions": [{"condition": "trigger", "id": ["ch01_single", "ch02_single"]}], "sequence": [MY_ACTION]})
        self.choose.append({**part("ch01_single")[1], "sequence": [MY_ACTION]})
        self.auto["actions"][0].update(default=[MY_ACTION], alias="Mein Name")
        self.auto["actions"].insert(0, {"delay": 1})
        self.auto["actions"].append(MY_ACTION)
        self.auto["actions"].append({"choose": [own_branch], "default": [MY_ACTION]})
        self.auto["triggers"].insert(0, {"trigger": "time", "at": "08:00:00"})
        self.auto["triggers"].append({"trigger": "state", "entity_id": "event.zweiter", "id": "ch01_single"})
        before = copy.deepcopy(self.list)
        out, written, notes = self.again()
        self.assertEqual((out, written, notes), (before, self.written, []))

    def test_update_and_add_keep_own_parts(self):
        self.auto["actions"].append(MY_ACTION)
        self.auto["actions"][0]["default"] = [MY_ACTION]
        self.auto["triggers"].append({"trigger": "time", "at": "08:00:00"})
        out, _, _ = self.again(expected("ch01_single", "ch02_single", "ch03_single", target="light.b"))
        block, extra = out[0]["actions"]
        self.assertEqual([b["sequence"][0]["data"]["entity_id"] for b in block["choose"]], ["light.b"] * 3)
        self.assertEqual((block["default"], extra), ([MY_ACTION], MY_ACTION))
        self.assertEqual([t.get("id") for t in out[0]["triggers"]], ["ch01_single", "ch02_single", None, "ch03_single"])

    def test_removed_link_leaves_own_parts(self):
        self.choose.append({**part("ch02_single")[1], "sequence": [MY_ACTION]})
        self.auto["actions"].append(MY_ACTION)
        out, written, _ = self.again(expected("ch01_single"))
        self.assertEqual(out[0]["actions"], [{"choose": [part("ch01_single")[1], {**part("ch02_single")[1], "sequence": [MY_ACTION]}]}, MY_ACTION])
        self.assertEqual(set(written), {"ch01_single"})

    def test_all_links_removed(self):
        self.assertEqual(sync(self.list, {}, self.written)[0], [])
        self.auto["actions"].append(MY_ACTION)
        out = sync(self.list, {}, self.written)[0]
        self.assertEqual((out[0]["triggers"], out[0]["actions"]), ([], [MY_ACTION]))

    def test_own_block_is_not_used_for_new_links(self):
        own = {"choose": [{"conditions": [{"condition": "sun", "after": "sunset"}], "sequence": [MY_ACTION]}], "default": [MY_ACTION]}
        self.auto["actions"].insert(0, own)
        out, _, _ = self.again(expected("ch01_single", "ch02_single", "ch03_single"))
        self.assertEqual(out[0]["actions"][0], own)
        self.assertEqual(len(out[0]["actions"][1]["choose"]), 3)
        self.auto["actions"] = [own]
        out, _, _ = sync(self.list, expected("ch03_single"), {})
        self.assertEqual(out[0]["actions"][1], own)
        self.assertEqual(out[0]["actions"][0]["choose"], [part("ch03_single")[1]])

    def test_own_second_branch_before_ours(self):
        mine = {**part("ch01_single")[1], "sequence": [MY_ACTION]}
        self.choose.insert(0, mine)
        out, _, notes = self.again(expected("ch01_single", "ch02_single", target="light.b"))
        choose = out[0]["actions"][0]["choose"]
        self.assertEqual((choose[0], choose[1], notes), (mine, part("ch01_single", "light.b")[1], []))

    def test_rename_with_second_branch(self):
        self.choose.append({**part("ch01_single")[1], "sequence": [MY_ACTION]})
        out, written = auto.rename_in_module(self.list, "m", self.written, {"light.a": "light.neu", "event.ch01_single": "event.neu"})
        exp = expected("ch01_single", "ch02_single", target="light.neu")
        exp["ch01_single"][0]["entity_id"] = ["event.neu"]
        self.assertEqual(sync(out, exp, written), (out, written, []))

    def test_force_still_replaces_everything(self):
        self.auto["actions"].append(MY_ACTION)
        out, _, _ = sync(self.list, expected("ch05_single"), self.written, True)
        self.assertEqual(out[0]["actions"], [{"choose": [part("ch05_single")[1]]}])


if __name__ == "__main__":
    unittest.main()
