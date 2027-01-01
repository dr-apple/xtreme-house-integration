"""Firmware der Module: passendes Repo, Versionen und Aufbau des Uploads.

Bewusst frei von Home-Assistant-Importen, damit es ohne HA testbar ist.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import zlib
from dataclasses import dataclass

# Anfang der Modul-Kennung -> (GitHub-Repo mit den Releases, erste Version mit sicherem Upload).
# Das Repo kommt absichtlich nicht aus der MQTT-Nachricht: sonst bestimmte die, welche Firmware installiert wird.
_TYPES = {
    "xh16io": ("dr-apple/xtreme-house-16-channel-io", "0.1.34"),
    "relais16": ("dr-apple/xtreme-house-16-channel-relay", "0.1.36"),
    "xhdc": ("dr-apple/xtreme-house-dc-dimmer", "0.2.23"),
    "xh25": ("dr-apple/xtreme-house-2.5", "0.1.0"),
    "xh1l": ("dr-apple/xtreme-house-1l", "0.1.0"),
    "xhsm": ("dr-apple/xtreme-house-s-mini", "0.1.0"),
    "xhs60": ("dr-apple/xtreme-house-iplug-s60", "0.1.0"),
    "xhir": ("dr-apple/xtreme-house-ir-bridge", "0.1.0"),
}
# Diese Geräte melden sich zweimal: <kennung> sind die Ausgänge, <kennung>_in die Eingänge
_SPLIT = ("xh25", "xh1l", "xhsm")
# Module ohne Eingänge: hier gibt es keine Taster zuzuordnen
_OUTPUT_ONLY = ("relais16", "xhdc", "xhs60")

# Der Sonoff Mini hat nur 1 MB Speicher, seine Firmware wird deshalb gepackt übertragen. Das Gerät entpackt sie selbst
_PACKED_URL = f"https://github.com/{_TYPES['xhsm'][0]}/releases/"
_PACKED_MAX = 0xF6000  # entpackt höchstens so groß

MAX_SIZE = 0x1C0000  # so viel passt beim größten Gerät (iPlug S60, ESP32) in den Speicher
BOUNDARY = "xtremehousefirmware"


@dataclass(frozen=True)
class Release:
    version: str
    url: str  # Download-Adresse der .bin
    page: str
    notes: str
    sha256: str | None


def _type_of(key: str) -> str | None:
    return next((t for t in _TYPES if key == t or key.startswith((f"{t}-", f"{t}_"))), None)


def is_input_part(key: str) -> bool:
    return _type_of(key) in _SPLIT and key.endswith("_in")


def input_key(key: str) -> str:
    """Kennung der Eingänge eines Moduls. 2.5, 1L und S-Mini haben einen Eintrag, ihre Eingänge heißen aber <kennung>_in."""
    return f"{key}_in" if _type_of(key) in _SPLIT and not is_input_part(key) else key


def is_own_button(ident: str) -> bool:
    """Der Taster des iPlug S60 gehört fest zur Steckdose und ist kein eigenes Modul."""
    return _type_of(ident) == "xhs60" and "_in_" in ident


def repo_for(key: str) -> str | None:
    """GitHub-Repo der Firmware eines Moduls. Bei getrennter Anmeldung gehört sie zu den Ausgängen."""
    kind = None if is_input_part(key) else _type_of(key)
    return _TYPES[kind][0] if kind else None


def has_inputs(key: str) -> bool:
    kind = _type_of(key)
    return kind not in _OUTPUT_ONLY


def is_target(key: str) -> bool:
    """Lässt sich das Modul schalten? Eingangsmodule und die Eingänge von 2.5, 1L und S-Mini melden nur Taster."""
    return _type_of(key) != "xh16io" and not is_input_part(key)


def is_ir(key: str) -> bool:
    """IR Bridge: Eingänge sind gespeicherte Fernbedienungs-Befehle. Sie kennt nur kurz und lang."""
    return _type_of(key) == "xhir"


def version_tuple(version: str | None) -> tuple[int, ...]:
    """"v0.1.34" -> (0, 1, 34), leer bei unbekanntem Format."""
    try:
        return tuple(int(p) for p in (version or "").strip().lstrip("vV").split("."))
    except ValueError:
        return ()


def needs_restart(key: str, installed: str | None) -> bool:
    """Ältere Firmware kann nach einem abgebrochenen Upload zerstört werden: dort vorher neu starten."""
    kind = _type_of(key)
    return bool(kind) and version_tuple(installed) < version_tuple(_TYPES[kind][1])


def parse_state(payload: str) -> dict:
    """Firmware-Status <Modul>/fw/state lesen: installed_version, latest_version, ip."""
    try:
        data = json.loads(payload)
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    state = {k: data[k] for k in ("installed_version", "latest_version") if version_tuple(str(data.get(k) or ""))}
    try:
        address = ipaddress.IPv4Address(str(data.get("ip")))
    except ValueError:
        return state
    # Nur Adressen im eigenen Netz: dorthin gehen Firmware und Passwort
    if address.is_private and not address.is_unspecified and not address.is_loopback:
        state["ip"] = str(address)
    return state


def parse_release(repo: str, data: dict) -> Release | None:
    """Antwort von GitHub (releases/latest) auswerten."""
    version = str(data.get("tag_name") or "").lstrip("vV")
    base = f"https://github.com/{repo}/releases/"
    for asset in data.get("assets") or []:
        url = str(asset.get("browser_download_url") or "")
        name = str(asset.get("name") or "")
        # Das Abbild mit „factory“ ist für die erste Installation über USB, nicht für ein Update
        if name.endswith(".bin") and "factory" not in name and url.startswith(f"{base}download/"):
            break
    else:
        return None
    if not version_tuple(version):
        return None
    digest = str(asset.get("digest") or "")
    return Release(
        version=version,
        url=url,
        page=f"{base}tag/{data['tag_name']}",
        notes=str(data.get("body") or ""),
        sha256=digest.removeprefix("sha256:") if digest.startswith("sha256:") else None,
    )


def image_error(image: bytes, release: Release) -> str | None:
    """Heruntergeladene Datei prüfen, bevor sie an ein Gerät geht."""
    if not 100_000 < len(image) <= MAX_SIZE:
        return "unerwartete Größe"
    if release.url.startswith(_PACKED_URL):
        try:
            unpacker = zlib.decompressobj(31)
            raw = unpacker.decompress(image, _PACKED_MAX + 1)
        except zlib.error:
            return "keine Firmware-Datei"
        if not unpacker.eof or unpacker.unused_data or not raw or raw[0] != 0xE9:
            return "keine Firmware-Datei"
    elif image[0] != 0xE9:
        return "keine Firmware-Datei"
    if release.sha256 and hashlib.sha256(image).hexdigest() != release.sha256:
        return "Prüfsumme stimmt nicht"
    return None


def multipart(image: bytes) -> bytes:
    """Formular mit der Firmware, wie es der Browser an /api/update schickt."""
    head = (
        f"--{BOUNDARY}\r\n"
        'Content-Disposition: form-data; name="firmware"; filename="firmware.bin"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    )
    return head.encode() + image + f"\r\n--{BOUNDARY}--\r\n".encode()
