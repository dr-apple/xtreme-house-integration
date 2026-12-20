import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "xtreme_house"))

from grouping import Channel, Module, suggest_targets  # noqa: E402


def _module(key, channels):
    return Module(key, key, None, None, [Channel(n, name, "Labor", kind) for n, name, kind in channels])


class PrefixSuggestTests(unittest.TestCase):
    def setUp(self):
        self.relais = _module(
            "relais16",
            [(3, "Garagentor", "rl"), (5, "Leinwand", "rl"), (13, "Lautsprecher", "ch"), (7, "E-Heizung", "ch")],
        )

    def test_garage_matches_garagentor(self):
        result = suggest_targets("Garage Auf", "Labor", [self.relais])
        self.assertEqual(result[0][1].number, 3)

    def test_leinw_matches_leinwand(self):
        result = suggest_targets("Leinw Auf", "Labor", [self.relais])
        self.assertEqual(result[0][1].number, 5)

    def test_lautsprech_matches_lautsprecher(self):
        result = suggest_targets("Lautsprech", "Labor", [self.relais])
        self.assertEqual(result[0][1].number, 13)

    def test_short_words_do_not_prefix_match(self):
        # "auf" ist zu kurz für einen Wortanfang und darf nicht mit "Aufzug" treffen
        other = _module("x", [(1, "Aufzug", "ch")])
        self.assertEqual(suggest_targets("Auf", None, [other]), [])

    def test_channel_numbers_are_ignored(self):
        # Gleiche Nummer, anderer Name: kein Treffer über die Nummer
        other = _module("y", [(3, "Ventilator", "ch")])
        self.assertEqual(suggest_targets("Garage Auf", None, [other]), [])


if __name__ == "__main__":
    unittest.main()
