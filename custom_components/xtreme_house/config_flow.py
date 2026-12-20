"""Einrichtung der xtreme-house-Module: je Modul ein Eintrag."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import SelectOptionDict, SelectSelector, SelectSelectorConfig

from .const import DOMAIN
from .discovery import async_find_modules


class XtremeHouseConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Richtet ein gefundenes Modul ein."""

    VERSION = 1

    def __init__(self) -> None:
        self._key = ""
        self._name = ""
        self._channels = 0

    async def async_step_discovery(self, discovery_info: dict) -> FlowResult:
        """Automatisch gemeldetes neues Modul."""
        self._take(discovery_info)
        return await self.async_step_confirm()

    async def async_step_user(self, user_input: dict | None = None) -> FlowResult:
        """Manuell: ein Modul aus der Liste wählen."""
        configured = {entry.unique_id for entry in self._async_current_entries()}
        modules = [m for m in async_find_modules(self.hass) if m.key not in configured]
        if not modules:
            return self.async_abort(reason="no_new_modules")
        if user_input is not None:
            chosen = next(m for m in modules if m.key == user_input["module"])
            self._take({"key": chosen.key, "name": chosen.name, "channels": len(chosen.channels)})
            return await self.async_step_confirm()
        schema = vol.Schema(
            {
                vol.Required("module"): SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=m.key, label=m.name) for m in modules],
                    )
                )
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_confirm(self, user_input: dict | None = None) -> FlowResult:
        """Bestätigen und Eintrag anlegen."""
        await self.async_set_unique_id(self._key)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title=self._name, data={"key": self._key})
        return self.async_show_form(
            step_id="confirm",
            description_placeholders={"name": self._name, "channels": str(self._channels)},
        )

    def _take(self, info: dict) -> None:
        self._key = info["key"]
        self._name = info["name"]
        self._channels = info.get("channels", 0)
        self.context["title_placeholders"] = {"name": self._name}
