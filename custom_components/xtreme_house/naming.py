"""Entity-IDs aus Raum, Gerät und Entität bilden: switch.kueche_backofen. Ohne Home Assistant prüfbar."""

from __future__ import annotations

import re
import unicodedata

_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "Ä": "ae", "Ö": "oe", "Ü": "ue", "ẞ": "ss"})
# Kurzformen gelten beim Vergleich als gleich: "EG Badezimmer Rollladen" im Raum "Erdgeschoss Badezimmer"
_FLOORS = {"eg": "erdgeschoss", "og": "obergeschoss", "dg": "dachgeschoss", "kg": "kellergeschoss", "ug": "untergeschoss"}


def tokens(text: str | None) -> list[str]:
    """Wörter in Kleinbuchstaben, Umlaute als ae/oe/ue/ss."""
    text = unicodedata.normalize("NFC", text or "").translate(_UMLAUTS)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return [t for t in re.split(r"[^a-z0-9]+", text) if t]


def _join(left: list[str], right: list[str]) -> list[str]:
    """Aneinanderhängen, dabei Doppeltes an der Nahtstelle nur einmal nehmen."""
    a, b = ([_FLOORS.get(t, t) for t in part] for part in (left, right))
    for size in range(min(len(a), len(b)), 0, -1):
        if a[-size:] == b[:size] and any(not t.isdigit() for t in b[:size]):
            return left + right[size:]
    return left + right


def object_id(room: str | None, device: str | None, entity: str | None) -> str:
    """raum_gerät_entität, z. B. kueche_backofen_leistung."""
    return "_".join(_join(_join(tokens(room), tokens(device)), tokens(entity)))


def matches(entity_id: str, wanted: str) -> bool:
    """Passt die ID schon? Eine angehängte Nummer (_2) vergibt Home Assistant bei gleichen Namen."""
    current = entity_id.split(".", 1)[-1]
    return current == wanted or re.fullmatch(re.escape(wanted) + r"_\d+", current) is not None


def replace_ids(value, renames: dict[str, str]):
    """Alte IDs in einer verschachtelten Struktur ersetzen, auch in Vorlagen. Nur ganze IDs, nie Teile davon."""
    if not renames:
        return value
    pattern = re.compile(r"(?:(?<![\w.])|(?<=\bstates\.))(" + "|".join(re.escape(k) for k in sorted(renames, key=len, reverse=True)) + r")(?!\w)")

    def walk(item):
        if isinstance(item, str):
            return pattern.sub(lambda m: renames[m.group(1)], item)
        if isinstance(item, dict):
            return {walk(k): walk(v) for k, v in item.items()}
        if isinstance(item, (list, tuple)):
            return [walk(v) for v in item]
        return item

    return walk(value)


def find_ids(text: str, ids: set[str]) -> set[str]:
    """Welche der IDs kommen im Text als ganzes Wort vor?"""
    return {m for m in re.findall(r"(?<![\w.])(?:states\.)?([a-z_]+\.\w+)", text) if m in ids}
