"""Konstanten der xtreme house Integration."""

DOMAIN = "xtreme_house"

SOURCE_DISCOVERY = "discovery"

# Tastermodi
MODE_SINGLE = "single"
MODE_DOUBLE = "double"
MODE_LONG = "long"

# Ereignis, das das Taster-Modul per MQTT sendet: <base>/<id>/event, Payload z. B. "ch03:single"
EVENT_SUFFIX = "/event"
