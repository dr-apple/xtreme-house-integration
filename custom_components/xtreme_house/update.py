"""Firmware-Updates der Module: Stand von GitHub, Installation über die Weboberfläche des Moduls."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
from datetime import timedelta
from typing import Any

import aiohttp
from homeassistant.components import mqtt
from homeassistant.components.update import UpdateDeviceClass, UpdateEntity, UpdateEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, PlatformNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator, UpdateFailed

from .const import CONF_FW_ENTITY_DISABLED, CONF_WEB_PASSWORD
from .discovery import async_module_device
from .firmware import (
    BOUNDARY,
    MAX_SIZE,
    Release,
    image_error,
    multipart,
    needs_restart,
    parse_release,
    parse_state,
    repo_for,
)

_LOGGER = logging.getLogger(__name__)

CHECK_INTERVAL = timedelta(hours=6)
CHUNK = 4096
RESTART_DELAY_S = 6  # so lange dauert es höchstens, bis das Modul nach dem Befehl wirklich neu startet
POLL_S = 2
RESTART_TIMEOUT_S = 60
BUSY_TIMEOUT_S = 90
UPLOAD_TIMEOUT_S = 120


def _module_url(ip: str, path: str) -> str:
    return f"http://{ip}{path}"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    """Update-Entität des Moduls anlegen."""
    key = entry.unique_id or ""
    repo = repo_for(key)
    if not repo:
        return
    if not await mqtt.async_wait_for_mqtt_client(hass):
        raise PlatformNotReady("MQTT ist nicht bereit")
    if not (device := async_module_device(hass, key)):
        raise PlatformNotReady(f"Gerät {key} ist noch nicht über MQTT angemeldet")
    coordinator = ReleaseCoordinator(hass, entry, repo)
    await coordinator.async_refresh()  # ohne GitHub geht es trotzdem weiter, dann ohne Installation
    async_add_entities([ModuleUpdate(coordinator, entry, key, device)])
    _disable_firmware_entity(hass, entry, key)


@callback
def _disable_firmware_entity(hass: HomeAssistant, entry: ConfigEntry, key: str) -> None:
    """Die Anzeige aus der Firmware einmalig abschalten, sonst stünde jedes Update doppelt da."""
    if entry.data.get(CONF_FW_ENTITY_DISABLED):
        return
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("update", "mqtt", f"{key}_fw")
    if not entity_id or registry.async_get(entity_id).disabled_by:
        return
    registry.async_update_entity(entity_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION)
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_FW_ENTITY_DISABLED: True})


@callback
def async_restore_firmware_entity(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Beim Entfernen des Moduls die Anzeige aus der Firmware wieder einschalten."""
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("update", "mqtt", f"{entry.unique_id}_fw")
    if (
        entry.data.get(CONF_FW_ENTITY_DISABLED)
        and entity_id
        and registry.async_get(entity_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION
    ):
        registry.async_update_entity(entity_id, disabled_by=None)


class ReleaseCoordinator(DataUpdateCoordinator[Release]):
    """Neuestes Release eines Firmware-Repos."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, repo: str) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=f"xtreme house {repo}", update_interval=CHECK_INTERVAL
        )
        self.repo = repo

    async def _async_update_data(self) -> Release:
        try:
            async with async_get_clientsession(self.hass).get(
                f"https://api.github.com/repos/{self.repo}/releases/latest",
                headers={"Accept": "application/vnd.github+json"},
                timeout=aiohttp.ClientTimeout(total=30),
            ) as response:
                response.raise_for_status()
                release = parse_release(self.repo, await response.json())
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise UpdateFailed(f"GitHub: {err}") from err
        if not release:
            raise UpdateFailed("Release ohne Firmware-Datei")
        return release


class ModuleUpdate(CoordinatorEntity[ReleaseCoordinator], UpdateEntity):
    """Firmware eines Moduls."""

    _attr_has_entity_name = True
    _attr_name = "Firmware"
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: ReleaseCoordinator, entry: ConfigEntry, key: str, device: dr.DeviceEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._key = key
        self._state: dict = {}
        self._attr_unique_id = f"{key}_firmware"
        # Ans Gerät hängen, das das Modul selbst über MQTT anlegt. Mit device_info entstünde ein zweites
        self.device_entry = device
        self._attr_title = entry.title

    @property
    def available(self) -> bool:
        """Auch ohne GitHub anzeigen, was installiert ist."""
        return self._attr_installed_version is not None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(await mqtt.async_subscribe(self.hass, f"{self._key}/fw/state", self._on_state))
        self._refresh()

    @callback
    def _on_state(self, message: Any) -> None:
        self._state = parse_state(message.payload)
        self._refresh()
        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._refresh()
        super()._handle_coordinator_update()

    @callback
    def _refresh(self) -> None:
        release = self.coordinator.data
        installed = self._state.get("installed_version")
        if not installed:
            # Firmware ohne Statusmeldung (DC-Dimmer bis 0.2.23): Version aus der Geräteverwaltung
            device = async_module_device(self.hass, self._key)
            installed = device.sw_version if device else None
        self._attr_installed_version = installed
        self._attr_latest_version = release.version if release else self._state.get("latest_version")
        self._attr_release_url = release.page if release else None
        features = UpdateEntityFeature(0)
        if release:
            features |= UpdateEntityFeature.RELEASE_NOTES
            if self._state.get("ip"):
                features |= UpdateEntityFeature.INSTALL | UpdateEntityFeature.PROGRESS
        self._attr_supported_features = features

    async def async_release_notes(self) -> str | None:
        return self.coordinator.data.notes if self.coordinator.data else None

    # ---------- Installation ----------
    async def async_install(self, version: str | None, backup: bool, **kwargs: Any) -> None:
        """Firmware laden, prüfen, genau einmal hochladen und auf die neue Version warten."""
        if self._attr_in_progress:
            raise HomeAssistantError("Das Update läuft bereits.")
        release = self.coordinator.data
        self._progress(None)
        try:
            image = await self._download(release)
            await self._check_access()
            old = needs_restart(self._key, self._attr_installed_version)
            if old:
                await self._restart()
            await self._upload(image, retry_busy=not old)
            await self._wait_for(release.version)
        finally:
            self._attr_in_progress = False
            self._attr_update_percentage = None
            self.async_write_ha_state()

    @callback
    def _progress(self, percent: int | None) -> None:
        self._attr_in_progress = True
        self._attr_update_percentage = percent
        self.async_write_ha_state()

    async def _download(self, release: Release) -> bytes:
        try:
            async with async_get_clientsession(self.hass).get(
                release.url, timeout=aiohttp.ClientTimeout(total=120)
            ) as response:
                response.raise_for_status()
                image = b""
                async for chunk in response.content.iter_chunked(65536):
                    image += chunk
                    if len(image) > MAX_SIZE:
                        break
        except (aiohttp.ClientError, TimeoutError) as err:
            raise HomeAssistantError(f"Firmware konnte nicht von GitHub geladen werden: {err}") from err
        if error := image_error(image, release):
            raise HomeAssistantError(f"Die Firmware-Datei wurde nicht installiert: {error}.")
        return image

    def _request(self, method: str, path: str, *, timeout: float = 10, **kwargs: Any):
        if password := self._entry.options.get(CONF_WEB_PASSWORD):
            login = base64.b64encode(f"admin:{password}".encode()).decode()
            kwargs["headers"] = {**kwargs.get("headers", {}), "Authorization": f"Basic {login}"}
        return async_get_clientsession(self.hass).request(
            method,
            _module_url(self._state["ip"], path),
            timeout=aiohttp.ClientTimeout(total=timeout),
            allow_redirects=False,
            **kwargs,
        )

    async def _info(self) -> tuple[int, dict]:
        async with self._request("GET", "/api/update/info") as response:
            return response.status, await response.json(content_type=None) if response.status == 200 else {}

    async def _check_access(self) -> None:
        try:
            status, _ = await self._info()
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise HomeAssistantError(f"Das Modul ist unter {self._state['ip']} nicht erreichbar.") from err
        if status == 401:
            raise HomeAssistantError(
                "Die Weboberfläche des Moduls ist mit einem Passwort geschützt. "
                "Trag es bei xtreme house unter „Passwort der Weboberfläche“ ein."
            )
        if status != 200:
            raise HomeAssistantError(f"Das Modul antwortet unerwartet ({status}).")

    async def _restart(self) -> None:
        """Alte Firmware: nur frisch gestartet ist sicher, dass kein abgebrochener Upload offen ist.

        Danach bleibt knapp eine Minute, bis das Modul selbst nach Updates sucht und Uploads stört.
        """
        try:
            async with self._request("POST", "/api/reboot") as response:
                response.raise_for_status()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise HomeAssistantError("Das Modul ließ sich vor dem Update nicht neu starten.") from err
        await asyncio.sleep(RESTART_DELAY_S)
        for _ in range(int(RESTART_TIMEOUT_S / POLL_S)):
            try:
                status, info = await self._info()
                if status == 200:
                    if info.get("st") == "checking":
                        raise HomeAssistantError("Das Modul sucht gerade selbst nach Updates. Bitte später erneut versuchen.")
                    return
            except (aiohttp.ClientError, TimeoutError, ValueError):
                pass
            await asyncio.sleep(POLL_S)
        raise HomeAssistantError("Das Modul ist nach dem Neustart nicht wieder erreichbar.")

    async def _upload(self, image: bytes, retry_busy: bool) -> None:
        body = multipart(image)

        async def chunks():
            shown = -1
            for start in range(0, len(body), CHUNK):
                yield body[start : start + CHUNK]
                percent = min(start + CHUNK, len(body)) * 100 // len(body)
                if percent >= shown + 5:
                    shown = percent
                    self._progress(percent)

        deadline = self.hass.loop.time() + BUSY_TIMEOUT_S
        while True:
            try:
                async with self._request(
                    "POST",
                    f"/api/update?md5={hashlib.md5(image, usedforsecurity=False).hexdigest()}",
                    timeout=UPLOAD_TIMEOUT_S,
                    data=chunks(),
                    headers={
                        "Content-Type": f"multipart/form-data; boundary={BOUNDARY}",
                        "Content-Length": str(len(body)),
                    },
                ) as response:
                    status = response.status
            except (aiohttp.ClientError, TimeoutError) as err:
                hint = "" if retry_busy else " Starte das Modul neu, bevor du es noch einmal versuchst."
                raise HomeAssistantError(f"Der Upload wurde abgebrochen.{hint}") from err
            if status == 200:
                return
            # Beschäftigt: das Modul sucht gerade selbst nach Updates oder ein anderer Upload läuft
            if status == 503 and retry_busy and self.hass.loop.time() < deadline:
                self._progress(None)
                await asyncio.sleep(POLL_S * 2)
                continue
            raise HomeAssistantError(f"Das Modul hat die Firmware abgelehnt ({status}). Es wurde nichts installiert.")

    async def _wait_for(self, version: str) -> None:
        self._progress(100)
        for _ in range(int(RESTART_TIMEOUT_S * 2 / POLL_S)):
            if self._attr_installed_version == version:
                return
            await asyncio.sleep(POLL_S)
        raise HomeAssistantError(f"Das Modul hat sich nach dem Update nicht mit Version {version} gemeldet.")
