"""Ziele beim Zuordnen: nur schaltbare Module, Vorschläge nur aus demselben Raum."""

from unittest.mock import patch

from custom_components.xtreme_house import config_flow
from custom_components.xtreme_house.binding import make_binding
from custom_components.xtreme_house.grouping import Channel, Module
from test_one_entry import _entry

TM1, TM2, OUT = "xh16io-tastermodul-1", "xh16io-tastermodul-2", "relais16-schaltschrank"
MODULES = [
    Module(TM1, "Tastermodul 1", None, None, [Channel(3, "Licht rechts", "Schlafzimmer", "ch")]),
    Module(TM2, "Tastermodul 2", None, None, [Channel(3, "Licht rechts", "Kinderzimmer", "ch"), Channel(4, "Pumpe", "Keller", "ch")]),
    Module(OUT, "Relais", None, None, [
        Channel(1, "Licht rechts", "Schlafzimmer", "ch"), Channel(2, "Licht rechts", "Kinderzimmer", "ch"), Channel(3, "Pumpe", None, "ch")]),
    Module("xh25_1_in", "Rollladen Eingänge", None, None, [Channel(1, "Licht rechts", "Kinderzimmer", "ch")]),
]


def _fields(form):
    return {str(k): k.default() for k in form["data_schema"].schema}


def _values(form, name="c3"):
    field = next(v for k, v in form["data_schema"].schema.items() if str(k) == name)
    return [o["value"] for o in field.config["options"]]


async def test_new_module(hass):
    flow = config_flow.XtremeHouseConfigFlow()
    flow.hass, flow.context, flow.handler, flow.flow_id = hass, {"source": "discovery"}, "xtreme_house", "x"
    flow._key, flow._name = TM2, "Tastermodul 2"
    with patch.object(config_flow, "async_find_modules", lambda hass: MODULES):
        form = await flow.async_step_mapping()
        pair = await flow.async_step_pair_target()
    assert _fields(form) == {"c3": f"{OUT}|2|ch", "c4": f"{OUT}|3|ch"}
    assert _values(form) == ["none"] + [f"{OUT}|{n}|ch" for n in (1, 2, 3)]
    assert TM1 not in form["description_placeholders"]["channels"] and "Tastermodul 1" not in form["description_placeholders"]["channels"]
    assert [o["value"] for o in next(iter(pair["data_schema"].schema.values())).config["options"]] == [OUT]


async def test_existing_link_stays_selectable(hass):
    """Wer den falschen Vorschlag früher übernommen hat, sieht ihn und kann ihn ändern."""
    wrong = make_binding(3, "single", "toggle", [{"module": TM1, "channel": 3, "kind": "ch"}])
    entry = _entry(hass, TM2, "Tastermodul 2", bindings=[wrong])
    options = config_flow.XtremeHouseOptionsFlow()
    options.hass, options.handler, options.context = hass, entry.entry_id, {}
    with patch.object(config_flow, "async_find_modules", lambda hass: MODULES):
        form = await options.async_step_mapping()
        options._channel, options._mode = 3, "double"
        targets = await options.async_step_add_targets()
    assert _fields(form)["c3"] == f"{TM1}|3|ch" and f"{TM1}|3|ch" in _values(form)
    assert _fields(targets)["targets"] == [f"{OUT}|2|ch"] and f"{TM1}|3|ch" not in _values(targets, "targets")
