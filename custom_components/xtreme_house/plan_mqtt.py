"""Zeitplan über MQTT holen und schreiben. Der Plan liegt im Gerät, Home Assistant speichert keine Kopie."""

from __future__ import annotations

import asyncio
import json

from homeassistant.components import mqtt
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .plan import parse_info, parse_plan, same_plan

READ_S = 5  # die gespeicherten Nachrichten kommen sofort, mehr Zeit nur für einen langsamen Broker
WRITE_S = 10  # das Gerät bestätigt mit dem neuen Stand, eine Update-Prüfung kann es einige Sekunden aufhalten


def has_plan(hass: HomeAssistant, key: str) -> bool:
    """Kann das Modul einen Zeitplan? Erkennbar am Schalter „Zeitschaltuhr“."""
    return er.async_get(hass).async_get_entity_id("switch", "mqtt", f"{key}_plan") is not None


class PlanLink:
    """Verbindung zum Zeitplan eines Moduls, nur solange er gebraucht wird: async with PlanLink(hass, key)."""

    def __init__(self, hass: HomeAssistant, key: str) -> None:
        self.hass = hass
        self.key = key
        self.plan: dict | None = None
        self.info: dict | None = None
        self.online: bool | None = None
        self._news = asyncio.Event()
        self._unsub: list = []

    async def __aenter__(self) -> PlanLink:
        if not await mqtt.async_wait_for_mqtt_client(self.hass):
            raise HomeAssistantError("MQTT ist nicht verbunden")
        try:
            for topic in ("plan/state", "plan/info", "availability"):
                self._unsub.append(await mqtt.async_subscribe(self.hass, f"{self.key}/{topic}", self._on_message))
            if not await self._wait(lambda: self.plan and self.info and self.online is not None, READ_S):
                raise HomeAssistantError("Das Gerät hat keinen Zeitplan gemeldet")
        except BaseException:
            self._close()
            raise
        return self

    async def __aexit__(self, *_exc) -> None:
        self._close()

    def _close(self) -> None:
        while self._unsub:
            self._unsub.pop()()

    @callback
    def _on_message(self, msg) -> None:
        topic = msg.topic.removeprefix(f"{self.key}/")
        if topic == "plan/state":
            self.plan = parse_plan(msg.payload) or self.plan
        elif topic == "plan/info":
            self.info = parse_info(msg.payload) or self.info
        else:
            self.online = msg.payload == "online"
        self._news.set()

    async def _wait(self, done, seconds: float) -> bool:
        try:
            async with asyncio.timeout(seconds):
                while not done():
                    self._news.clear()
                    await self._news.wait()
        except TimeoutError:
            return False
        return True

    async def write(self, plan: dict) -> None:
        """Den ganzen Plan ersetzen und auf die Bestätigung des Geräts warten."""
        if not self.online:
            raise HomeAssistantError("Das Gerät ist offline, der Zeitplan wurde nicht geändert")
        if same_plan(self.plan, plan):
            return
        await mqtt.async_publish(self.hass, f"{self.key}/plan/set", json.dumps(plan, separators=(",", ":")))
        if not await self._wait(lambda: same_plan(self.plan, plan), WRITE_S):
            raise HomeAssistantError("Das Gerät hat den Zeitplan nicht bestätigt")
