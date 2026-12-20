"""Einrichtung der xtreme-house-Module und Verknüpfungen Taster -> Ausgänge."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .binding import ACTIONS, MODES, make_binding
from .const import DOMAIN
from .discovery import async_find_modules
from .grouping import suggest_targets


def _target_value(module: str, channel: int, kind: str) -> str:
    return f"{module}|{channel}|{kind}"


def _parse_target(value: str) -> dict:
    module, channel, kind = value.split("|")
    return {"module": module, "channel": int(channel), "kind": kind}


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

    @staticmethod
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        """Optionen-Ablauf für Verknüpfungen."""
        return XtremeHouseOptionsFlow()


class XtremeHouseOptionsFlow(config_entries.OptionsFlow):
    """Verknüpfungen anlegen und entfernen."""

    def __init__(self) -> None:
        self._channel: int | None = None
        self._mode: str | None = None

    def _bindings(self) -> list[dict]:
        return list(self.config_entry.options.get("bindings", []))

    async def async_step_init(self, user_input: dict | None = None) -> FlowResult:
        """Menü: hinzufügen oder entfernen."""
        return self.async_show_menu(step_id="menu", menu_options=["add_channel", "remove"])

    async def async_step_add_channel(self, user_input: dict | None = None) -> FlowResult:
        """Taster-Kanal und Modus wählen."""
        own = self._own_module()
        if own is None or not own.channels:
            return self.async_abort(reason="no_channels")
        if user_input is not None:
            self._channel = int(user_input["channel"])
            self._mode = user_input["mode"]
            return await self.async_step_add_targets()
        schema = vol.Schema(
            {
                vol.Required("channel"): SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=str(c.number), label=f"Kanal {c.number}: {c.name}") for c in own.channels]
                    )
                ),
                vol.Required("mode", default="single"): SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=m, label=m) for m in MODES],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="add_channel", data_schema=schema)

    async def async_step_add_targets(self, user_input: dict | None = None) -> FlowResult:
        """Ziele und Aktion wählen. Vorschläge nach Name und Raum sind vorausgewählt."""
        errors: dict[str, str] = {}
        modules = async_find_modules(self.hass)
        own = self._own_module()
        source = next(c for c in own.channels if c.number == self._channel)
        options = [
            SelectOptionDict(
                value=_target_value(m.key, c.number, c.kind),
                label=f"{m.name} – Kanal {c.number}: {c.name}",
            )
            for m in modules
            for c in m.channels
        ]
        if user_input is not None:
            targets = [_parse_target(v) for v in user_input["targets"]]
            try:
                binding = make_binding(self._channel, self._mode, user_input["action"], targets)
            except ValueError:
                errors["action"] = "action_mismatch"
            else:
                bindings = self._bindings() + [binding]
                return self.async_create_entry(title="", data={**self.config_entry.options, "bindings": bindings})

        suggested = [
            _target_value(key, ch.number, ch.kind)
            for key, ch in suggest_targets(source.name, source.area, modules)[:3]
        ]
        schema = vol.Schema(
            {
                vol.Required("targets", default=suggested): SelectSelector(
                    SelectSelectorConfig(options=options, multiple=True, mode=SelectSelectorMode.DROPDOWN)
                ),
                vol.Required("action", default="toggle"): SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=a, label=a) for a in ACTIONS],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="add_targets", data_schema=schema, errors=errors)

    async def async_step_remove(self, user_input: dict | None = None) -> FlowResult:
        """Eine Verknüpfung entfernen."""
        bindings = self._bindings()
        if not bindings:
            return self.async_abort(reason="no_bindings")
        if user_input is not None:
            index = int(user_input["binding"])
            remaining = [b for i, b in enumerate(bindings) if i != index]
            return self.async_create_entry(title="", data={**self.config_entry.options, "bindings": remaining})
        schema = vol.Schema(
            {
                vol.Required("binding"): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value=str(i), label=_describe(b)) for i, b in enumerate(bindings)
                        ]
                    )
                )
            }
        )
        return self.async_show_form(step_id="remove", data_schema=schema)

    def _own_module(self):
        """Das Modul dieses Eintrags (der Taster)."""
        for module in async_find_modules(self.hass):
            if module.key == self.config_entry.unique_id:
                return module
        return None


def _describe(binding: dict) -> str:
    targets = ", ".join(f"{t['module']} Kanal {t['channel']}" for t in binding["targets"])
    return f"Kanal {binding['channel']} {binding['mode']} -> {binding['action']}: {targets}"
