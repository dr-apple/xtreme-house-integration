"""Konstanten der xtreme house Integration."""

DOMAIN = "xtreme_house"

SOURCE_DISCOVERY = "discovery"

# Tastermodi
MODE_SINGLE = "single"
MODE_DOUBLE = "double"
MODE_LONG = "long"

# Ereignis, das das Taster-Modul per MQTT sendet: <Modul>/event, Payload {"ch": 3, "event_type": "single"}
EVENT_SUFFIX = "/event"
