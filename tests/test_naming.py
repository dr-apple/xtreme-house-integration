"""Entity-IDs aus Raum, Gerät und Entität."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))
from naming import find_ids, matches, object_id, replace_ids  # noqa: E402

for args, want in {
    ("Küche", "Backofen", None): "kueche_backofen",
    ("Küche", "Backofen", "Stromstärke"): "kueche_backofen_stromstaerke",
    ("Küche", "Backofen", "Überlast"): "kueche_backofen_ueberlast",
    ("Straße", "Tür", "Öffnen"): "strasse_tuer_oeffnen",
    (None, "IR Bridge", "Firmware"): "ir_bridge_firmware",
    ("Erdgeschoss Badezimmer", "EG Badezimmer Rollladen", "Leistung"): "erdgeschoss_badezimmer_rollladen_leistung",
    ("Erdgeschoss Badezimmer", "Badezimmer Rollladen", None): "erdgeschoss_badezimmer_rollladen",
    ("Labor", "Rollladen 1", "Rollladen 1 Laufzeit Auf"): "labor_rollladen_1_laufzeit_auf",
    ("Labor", "Lampe 1", "1 Extra"): "labor_lampe_1_1_extra",
    ("Büro", "Caf\u00e9-Lampe", "u\u0308ber"): "buero_cafe_lampe_ueber",
    ("Labor", "Labortisch", None): "labor_labortisch",
    ("", "", None): "",
}.items():
    assert object_id(*args) == want, (args, object_id(*args))

assert matches("switch.kueche_backofen", "kueche_backofen") and matches("switch.kueche_backofen_2", "kueche_backofen")
assert not matches("switch.kueche_backofen_neu", "kueche_backofen")

r = {"switch.a": "switch.b", "switch.a_2": "switch.c", "switch.b": "switch.d"}
data = {"x": ["switch.a", "switch.a_2", "switch.a_3", "xswitch.a", {"t": "{{ is_state('switch.a','on') }} states.switch.a"}], "n": 5}
assert replace_ids(data, r) == {"x": ["switch.b", "switch.c", "switch.a_3", "xswitch.a", {"t": "{{ is_state('switch.b','on') }} states.switch.b"}], "n": 5}
assert replace_ids(data, {}) is data
assert find_ids("a: switch.a_2, 'light.x' switch.abc", {"switch.a", "switch.a_2", "light.x"}) == {"switch.a_2", "light.x"}
assert find_ids("{{ states.switch.a.state }}", {"switch.a"}) == {"switch.a"}
print("ok")
