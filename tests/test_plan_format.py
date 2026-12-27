"""Zeitplan: Format, Prüfung und Texte."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))
from plan import check_slots, clean_slot, days_text, from_service, parse_info, parse_plan, same_plan, slot_text, to_service  # noqa: E402

for bits, text in {127: "täglich", 31: "Mo–Fr", 96: "Sa–So", 5: "Mo, Mi", 1: "Mo", 64: "So", 71: "Mo–Mi, So", 0: ""}.items():
    assert days_text(bits) == text, (bits, days_text(bits))

PLAN = '{"on":true,"slots":[{"on":true,"d":31,"t":"06:45","c":1,"a":"open"},{"on":false,"d":96,"t":"08:00","c":1,"a":"pos","v":50}]}'
INFO = parse_info('{"max":16,"ch":[{"c":1,"n":"Rollladen","a":["open","close","pos","neu"]}]}')
plan = parse_plan(PLAN)
assert INFO["ch"][0]["a"] == ["open", "close", "pos"]
assert [slot_text(s, INFO) for s in plan["slots"]] == ["Mo–Fr 06:45 · Rollladen: Auf", "Sa–So 08:00 · Rollladen: Position 50 % (pausiert)"]
assert slot_text({**plan["slots"][0], "a": "on"}, INFO).endswith("An (passt nicht zur Betriebsart)")
assert slot_text({**plan["slots"][0], "c": 2}, INFO) == "Mo–Fr 06:45 · Kanal 2: Auf (passt nicht zur Betriebsart)"
assert same_plan(plan, {"on": True, "slots": plan["slots"][::-1]}) and not same_plan(plan, {**plan, "on": False}) and not same_plan(None, plan)
for bad in ("", "[]", "{}", "1", '{"on":true,"slots":[{}]}', '{"on":true,"slots":[1]}', '{"on":true,"slots":[{"d":1,"t":"6:45","c":1,"a":"on"}]}'):
    assert parse_plan(bad) is None, bad
for bad in ("", "[]", "{}", '{"max":1,"ch":[{}]}'):
    assert parse_info(bad) is None, bad


def fails(func, *args):
    try:
        func(*args)
    except ValueError as err:
        return str(err)
    raise AssertionError(args)


ok = {"d": 1, "t": "06:45", "c": 1, "a": "open"}
assert clean_slot({**ok, "t": "06:45:00", "v": 7}) == {"on": True, **ok}
for change in ({"t": "24:00"}, {"t": "06:60"}, {"d": 0}, {"d": 128}, {"a": "x"}, {"a": "pos"}, {"a": "pos", "v": 101}, {"a": "pos", "v": -1}):
    fails(clean_slot, {**ok, **change})
assert "höchstens 16" in fails(check_slots, [ok] * 17, INFO)
assert "Kanal 1 kann „An“ nicht" in fails(check_slots, [{**ok, "a": "on"}], INFO)
fails(check_slots, [{**ok, "c": 2}], INFO)
assert [s["t"] for s in check_slots([{**ok, "t": "09:00"}, ok], INFO)] == ["06:45", "09:00"]
for slot in plan["slots"]:
    assert clean_slot(from_service(to_service(slot))) == slot
assert clean_slot(from_service({"time": "07:00", "action": "close"})) == {"on": True, "d": 127, "t": "07:00", "c": 1, "a": "close"}
assert from_service({"days": ["mon", "mon"], "time": "07:00", "action": "close"})["d"] == 1
print("ok")

# IR Bridge: Kanal = Kennung des Befehls, einzige Aktion ist Senden
ir = parse_info('{"max":16,"ch":[{"c":2,"n":"Bambu Lampe aus","a":["send"]}]}')
send = {"on": True, "d": 127, "t": "21:00", "c": 2, "a": "send"}
assert check_slots([send], ir) == [send] and slot_text(send, ir) == "täglich 21:00 · Bambu Lampe aus: Senden"
assert to_service(send)["action"] == "send" and "position" not in to_service(send)
assert "77" in fails(check_slots, [{**send, "c": 77}], ir)
