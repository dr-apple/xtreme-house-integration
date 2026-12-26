"""Konstanten der xtreme house Integration."""

DOMAIN = "xtreme_house"

SOURCE_DISCOVERY = "discovery"

SYNC_LOCK = f"{DOMAIN}_sync"  # zwei Schreiber gleichzeitig würden sich automations.yaml überschreiben

# Tastermodi
MODE_SINGLE = "single"
MODE_DOUBLE = "double"
MODE_LONG = "long"

# Ereignis, das das Taster-Modul per MQTT sendet: <Modul>/event, Payload {"ch": 3, "event_type": "single"}
EVENT_SUFFIX = "/event"

# Optionen und Daten eines Moduls
CONF_WEB_PASSWORD = "web_password"
CONF_FW_ENTITY_DISABLED = "fw_entity_disabled"
