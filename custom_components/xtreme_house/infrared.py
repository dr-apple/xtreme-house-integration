"""IR-Proxy der IR Bridge: Sender und Empfänger für Home Assistants Plattform "infrared".

Die Firmware meldet sich mit <Kennung>/ir/proxy. Gesendet wird über <Kennung>/ir/send, empfangen über <Kennung>/ir/rx:
Byte 0 = Trägerfrequenz in kHz, Byte 1 = 0, danach je Zeit 16 Bit in µs (little endian), abwechselnd Puls und Pause.
"""

from __future__ import annotations

import struct

from homeassistant.components import mqtt
from homeassistant.components.infrared import (
    InfraredCommand,
    InfraredEmitterEntity,
    InfraredReceivedSignal,
    InfraredReceiverEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, PlatformNotReady
from homeassistant.helpers import device_registry as dr

from .discovery import async_module_device
from .firmware import is_ir

MAX_TIMINGS = 800  # so viele fasst die Firmware
MAX_US = 0xFFFF


def encode(timings: list[int], modulation: int) -> bytes:
    """Zeiten mit Vorzeichen (Puls positiv, Pause negativ) in das Format der Firmware."""
    out: list[int] = []
    for value in timings:
        pulse = value > 0
        if not value or (not out and not pulse):
            continue
        if out and pulse == bool(len(out) % 2):
            out[-1] = min(out[-1] + abs(value), MAX_US)  # zweimal dieselbe Richtung hintereinander
        else:
            out.append(min(abs(value), MAX_US))
    if not out:
        raise HomeAssistantError("Der IR-Befehl enthält kein Signal.")
    if len(out) > MAX_TIMINGS:
        raise HomeAssistantError(f"Der IR-Befehl ist zu lang ({len(out)} Zeiten, höchstens {MAX_TIMINGS}).")
    return struct.pack(f"<BB{len(out)}H", round(modulation / 1000) if modulation else 38, 0, *out)


def decode(payload: bytes) -> InfraredReceivedSignal | None:
    """Empfang der Firmware in Zeiten mit Vorzeichen. Die Trägerfrequenz misst der Empfänger nicht."""
    if len(payload) < 4 or len(payload) % 2:
        return None
    values = struct.unpack(f"<{(len(payload) - 2) // 2}H", payload[2:])
    return InfraredReceivedSignal(timings=[-v if i % 2 else v for i, v in enumerate(values)])


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    """Entitäten anlegen, sobald die Firmware den Proxy meldet (ab 0.2.0)."""
    key = entry.unique_id or ""
    if not is_ir(key):
        return
    if not await mqtt.async_wait_for_mqtt_client(hass):
        raise PlatformNotReady("MQTT ist nicht bereit")
    if not (device := async_module_device(hass, key)):
        raise PlatformNotReady(f"Gerät {key} ist noch nicht über MQTT angemeldet")
    added = False

    @callback
    def _announced(message) -> None:
        nonlocal added
        if not added and message.payload:
            added = True
            async_add_entities([Emitter(key, device), Receiver(key, device)])

    entry.async_on_unload(await mqtt.async_subscribe(hass, f"{key}/ir/proxy", _announced))


class _Proxy:
    _attr_has_entity_name = True

    def __init__(self, key: str, device: dr.DeviceEntry, part: str) -> None:
        self._key = key
        self._attr_unique_id = f"{key}_ir_{part}"
        # Nicht als Klassenattribut: das überdeckt HAs Zwischenspeicher, "available" bliebe dann stehen
        self._attr_available = False
        # Ans Gerät hängen, das die Bridge selbst über MQTT anlegt
        self.device_entry = device

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        @callback
        def _availability(message) -> None:
            self._attr_available = message.payload == "online"
            self.async_write_ha_state()

        self.async_on_remove(await mqtt.async_subscribe(self.hass, f"{self._key}/availability", _availability))


class Emitter(_Proxy, InfraredEmitterEntity):
    """Sendediode der Bridge."""

    _attr_name = "IR-Sender"

    def __init__(self, key: str, device: dr.DeviceEntry) -> None:
        super().__init__(key, device, "emitter")

    async def async_send_command(self, command: InfraredCommand) -> None:
        payload = encode(command.get_raw_timings(), command.modulation)
        await mqtt.async_publish(self.hass, f"{self._key}/ir/send", payload)


class Receiver(_Proxy, InfraredReceiverEntity):
    """Empfänger der Bridge."""

    _attr_name = "IR-Empfänger"

    def __init__(self, key: str, device: dr.DeviceEntry) -> None:
        super().__init__(key, device, "receiver")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        @callback
        def _received(message) -> None:
            if signal := decode(message.payload):
                self._handle_received_signal(signal)

        self.async_on_remove(
            await mqtt.async_subscribe(self.hass, f"{self._key}/ir/rx", _received, encoding=None)
        )
