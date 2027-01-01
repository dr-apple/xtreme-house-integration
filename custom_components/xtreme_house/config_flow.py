"""Einrichtung der xtreme-house-Module als Assistent, und Optionen für Verknüpfungen."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
    TimeSelector,
)

from .binding import ACTIONS, HOLD_RUN_ACTIONS, MODES, action_for, make_binding
from .const import CONF_WEB_PASSWORD, DOMAIN
from .discovery import async_find_modules
from .firmware import has_inputs, input_key, is_input_part, is_ir, is_target
from .grouping import refresh_kinds, suggest_targets
from .plan import ACTION_NAMES, DAY_NAMES, WITH_VALUE, check_slots, slot_text
from .plan_mqtt import PlanLink, has_plan

NONE = "none"
IR_MODES = ("single", "long")


def _target_value(module: str, channel: int, kind: str) -> str:
    return f"{module}|{channel}|{kind}"


def _parse_target(value: str) -> dict:
    module, channel, kind = value.split("|")
    return {"module": module, "channel": int(channel), "kind": kind}


def _target_text(module_name: str, channel) -> str:
    """Kurzer Ziel-Text für die Übersicht: Modul · Kanal: Name (Raum)."""
    return f"{module_name} · {channel.name}" + (f" ({channel.area})" if channel.area else "")


def _overview_table(own, scope, options, current: dict | None = None) -> str:
    """Markdown-Tabelle: Eingang links, vorgeschlagenes Ziel rechts, je Zeile eine Zuordnung."""
    labels = {o.value if hasattr(o, "value") else o["value"]: (o.label if hasattr(o, "label") else o["label"]) for o in options}
    lines = ["| Eingang | Ziel |", "| --- | --- |"]
    for channel in own.channels:
        if current and channel.number in current:
            target = labels.get(current[channel.number], "–")
        else:
            suggestion = suggest_targets(channel.name, channel.area, scope)
            target = labels.get(_target_value(suggestion[0][0], suggestion[0][1].number, suggestion[0][1].kind), "–") if suggestion else "–"
        source = f"**{channel.number}** {channel.name}" + (f" ({channel.area})" if channel.area else "")
        lines.append(f"| {source} | {target} |")
    return "\n".join(lines)


def _target_options(modules) -> list[SelectOptionDict]:
    return [
        SelectOptionDict(
            value=_target_value(m.key, c.number, c.kind),
            label=f"{m.name} – Kanal {c.number}: {c.name}" + (f" ({c.area})" if c.area else ""),
        )
        for m in modules
        for c in m.channels
    ]


def _target_modules(hass, own_key: str, bindings: list[dict] | None = None) -> list:
    """Module, die man schalten kann. Schon verknüpfte bleiben wählbar, sonst ließe sich das Formular nicht speichern."""
    linked = {t["module"] for b in bindings or [] for t in b["targets"]}
    return [m for m in async_find_modules(hass) if m.key != own_key and (is_target(m.key) or m.key in linked)]


class XtremeHouseConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Assistent: ein gefundenes Modul einrichten und Eingänge zuordnen."""

    VERSION = 1

    _key: str = ""
    _name: str = ""
    _channels: int = 0
    _scope: list | None = None  # Ziel-Module; None = alle anderen Module

    async def async_step_discovery(self, discovery_info: dict) -> FlowResult:
        """Automatisch gemeldetes neues Modul."""
        self._take(discovery_info)
        return await self.async_step_confirm()

    async def async_step_user(self, user_input: dict | None = None) -> FlowResult:
        """Manuell: ein Modul aus der Liste wählen."""
        configured = {entry.unique_id for entry in self._async_current_entries()}
        modules = [m for m in async_find_modules(self.hass) if m.key not in configured and not is_input_part(m.key)]
        if not modules:
            return self.async_abort(reason="no_new_modules")
        if user_input is not None:
            chosen = next(m for m in modules if m.key == user_input["module"])
            self._take({"key": chosen.key, "name": chosen.name, "channels": len(chosen.channels)})
            return await self.async_step_confirm()
        schema = vol.Schema(
            {
                vol.Required("module"): SelectSelector(
                    SelectSelectorConfig(options=[SelectOptionDict(value=m.key, label=m.name) for m in modules])
                )
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_confirm(self, user_input: dict | None = None) -> FlowResult:
        """Modul bestätigen. Der Eintrag wird erst am Ende angelegt."""
        await self.async_set_unique_id(self._key)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            if not has_inputs(self._key) or input_key(self._key) != self._key:
                # Relais und Dimmer haben keine Taster zum Zuordnen. Beim 2.5 schalten sie im Gerät,
                # weitere Verknüpfungen gibt es bei Bedarf über das Zahnrad
                return self.async_create_entry(title=self._name, data={"key": self._key}, options={"bindings": []})
            own = next((m for m in async_find_modules(self.hass) if m.key == self._key), None)
            if own is not None and not own.channels:
                # Neues Modul, noch kein Kanal eingerichtet: es gibt nichts zuzuordnen, das geht später über das Zahnrad
                return self.async_create_entry(title=self._name, data={"key": self._key}, options={"bindings": []})
            return await self.async_step_setup_mode()
        return self.async_show_form(
            step_id="confirm",
            description_placeholders={"name": self._name, "channels": str(self._channels)},
        )

    async def async_step_setup_mode(self, user_input: dict | None = None) -> FlowResult:
        """Konfiguration behalten (Vorschläge nach Name und Raum) oder als neu behandeln."""
        if user_input is not None:
            if user_input["mode"] == "keep":
                self._scope = None
                return await self.async_step_mapping()
            return await self.async_step_link_type()
        schema = vol.Schema(
            {
                vol.Required("mode", default="keep"): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value="keep", label="Konfiguration behalten und passende Geräte suchen"),
                            SelectOptionDict(value="new", label="Als neues Gerät einrichten"),
                        ],
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="setup_mode", data_schema=schema)

    async def async_step_link_type(self, user_input: dict | None = None) -> FlowResult:
        """Neues Gerät: 1:1 mit einem Modul oder Kanal für Kanal."""
        if user_input is not None:
            if user_input["link"] == "pair":
                return await self.async_step_pair_target()
            self._scope = None
            return await self.async_step_mapping()
        schema = vol.Schema(
            {
                vol.Required("link", default="pair"): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value="pair", label="1:1 mit einem Modul verknüpfen"),
                            SelectOptionDict(value="channels", label="Kanal für Kanal, über mehrere Module"),
                        ],
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="link_type", data_schema=schema)

    async def async_step_pair_target(self, user_input: dict | None = None) -> FlowResult:
        """Zielmodul für die 1:1-Verknüpfung wählen."""
        others = _target_modules(self.hass, self._key)
        if not others:
            return self.async_abort(reason="no_targets")
        if user_input is not None:
            self._scope = [m for m in others if m.key == user_input["module"]]
            return await self.async_step_mapping()
        schema = vol.Schema(
            {
                vol.Required("module"): SelectSelector(
                    SelectSelectorConfig(options=[SelectOptionDict(value=m.key, label=m.name) for m in others])
                )
            }
        )
        return self.async_show_form(step_id="pair_target", data_schema=schema)

    async def async_step_mapping(self, user_input: dict | None = None) -> FlowResult:
        """Zuordnung je Eingangskanal. Vorschläge sind nach Name und Raum vorausgewählt."""
        own = next((m for m in async_find_modules(self.hass) if m.key == self._key), None)
        if own is None or not own.channels:
            return self.async_abort(reason="no_channels")
        scope = self._scope if self._scope is not None else _target_modules(self.hass, self._key)
        options = _target_options(scope)

        if user_input is not None:
            bindings = []
            for channel in own.channels:
                value = user_input.get(f"c{channel.number}", NONE)
                if value == NONE:
                    continue
                target = _parse_target(value)
                bindings.append(
                    make_binding(channel.number, "single", action_for(channel.number, target["kind"], not is_ir(own.key)), [target])
                )
            return self.async_create_entry(
                title=self._name,
                data={"key": self._key},
                options={"bindings": bindings},
            )

        fields = {}
        for channel in own.channels:
            suggestion = suggest_targets(channel.name, channel.area, scope)
            default = _target_value(*(suggestion[0][0], suggestion[0][1].number, suggestion[0][1].kind)) if suggestion else NONE
            fields[vol.Optional(f"c{channel.number}", default=default)] = SelectSelector(
                SelectSelectorConfig(
                    options=[SelectOptionDict(value=NONE, label="keine Zuordnung")] + options,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        return self.async_show_form(
            step_id="mapping",
            data_schema=vol.Schema(fields),
            description_placeholders={"channels": _overview_table(own, scope, options)},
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

    _channel: int | None = None
    _mode: str | None = None
    _partner: int | None = None
    _slot: dict | None = None  # Schaltzeit, die gerade bearbeitet wird
    _slots: list[dict] = []

    def _bindings(self) -> list[dict]:
        return refresh_kinds(self.config_entry.options.get("bindings", []), async_find_modules(self.hass))

    async def async_step_init(self, user_input: dict | None = None) -> FlowResult:
        """Menü: hinzufügen oder entfernen."""
        links = ["mapping", "add_channel", "remove"] if has_inputs(self.config_entry.unique_id or "") else []
        if has_plan(self.hass, self.config_entry.unique_id or ""):
            links.insert(0, "schedule")
        return self.async_show_menu(step_id="init", menu_options=[*links, "web_password"])

    async def async_step_schedule(self, user_input: dict | None = None, error: str | None = None) -> FlowResult:
        """Zeitplan des Geräts: Übersicht, daraus eine Schaltzeit wählen oder eine neue anlegen."""
        if user_input is not None:
            choice = user_input["slot"]
            if choice == "done":
                return self.async_create_entry(title="", data=dict(self.config_entry.options))
            self._slot = None if choice == "new" else self._slots[int(choice)]
            return await self.async_step_schedule_slot()
        try:
            async with PlanLink(self.hass, self.config_entry.unique_id) as link:
                plan, info = link.plan, link.info
        except HomeAssistantError as err:
            return self.async_abort(reason="schedule_failed", description_placeholders={"error": str(err)})
        self._slots = plan["slots"]
        texts = [slot_text(s, info) for s in self._slots]
        options = [SelectOptionDict(value=str(i), label=text) for i, text in enumerate(texts)]
        if len(texts) < info["max"] and info["ch"]:
            options.append(SelectOptionDict(value="new", label="Neue Schaltzeit"))
        options.append(SelectOptionDict(value="done", label="Fertig"))
        overview = "\n".join(f"- {text}" for text in texts) or "Noch keine Schaltzeiten."
        if not plan["on"]:
            overview = f"**Die Zeitschaltuhr ist pausiert.**\n\n{overview}"
        return self.async_show_form(
            step_id="schedule",
            data_schema=vol.Schema(
                {
                    vol.Required("slot", default="new" if not texts else "done"): SelectSelector(
                        SelectSelectorConfig(options=options, mode=SelectSelectorMode.LIST)
                    )
                }
            ),
            description_placeholders={"plan": overview},
        )

    async def async_step_schedule_slot(self, user_input: dict | None = None) -> FlowResult:
        """Eine Schaltzeit anlegen, ändern oder löschen. Gespeichert wird sofort im Gerät."""
        errors: dict[str, str] = {}
        message = ""
        info: dict | None = None
        try:
            async with PlanLink(self.hass, self.config_entry.unique_id) as link:
                info = link.info
                if user_input is not None:
                    slots = list(link.plan["slots"])
                    if self._slot is not None:
                        if self._slot not in slots:
                            # Inzwischen am Gerät geändert: nichts überschreiben, neue Übersicht zeigen
                            return await self.async_step_schedule()
                        slots.remove(self._slot)
                    try:
                        if not user_input.get("delete"):
                            slots.append(_slot_from_form(user_input))
                        slots = check_slots(slots, info)
                    except ValueError as err:
                        errors["base"], message = "schedule_invalid", str(err)
                    else:
                        await link.write({"on": link.plan["on"], "slots": slots})
        except HomeAssistantError as err:
            errors["base"], message = "schedule_invalid", str(err)
            if info is None:  # keine Verbindung zum Zeitplan, das Formular lässt sich nicht zeigen
                return self.async_abort(reason="schedule_failed", description_placeholders={"error": str(err)})
        if user_input is not None and not errors:
            return await self.async_step_schedule()

        slot = self._slot or {"on": True, "d": 31, "t": "07:00"}
        values = user_input or {
            "days": [str(i) for i in range(7) if slot["d"] >> i & 1],
            "time": f"{slot['t']}:00",
            "enabled": slot["on"],
            **({"target": f"{slot['c']}|{slot['a']}"} if self._slot else {}),
            **({"position": slot["v"]} if "v" in slot else {}),
        }
        targets = [
            SelectOptionDict(value=f"{c['c']}|{a}", label=f"{c['n']}: {ACTION_NAMES[a]}") for c in info["ch"] for a in c["a"]
        ]
        known = {t["value"] for t in targets}
        if values.get("target") not in known:  # nach einem Wechsel der Betriebsart neu wählen
            values = {**values, "target": targets[0]["value"]} if targets else values
        fields: dict = {
            vol.Required("days", default=values["days"]): SelectSelector(
                SelectSelectorConfig(
                    options=[SelectOptionDict(value=str(i), label=name) for i, name in enumerate(DAY_NAMES)],
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                )
            ),
            vol.Required("time", default=values["time"]): TimeSelector(),
            vol.Required("target", default=values.get("target")): SelectSelector(
                SelectSelectorConfig(options=targets, mode=SelectSelectorMode.DROPDOWN)
            ),
        }
        if any(a in WITH_VALUE for c in info["ch"] for a in c["a"]):
            fields[vol.Optional("position", description={"suggested_value": values.get("position", 50)})] = NumberSelector(
                NumberSelectorConfig(min=0, max=100, step=1, unit_of_measurement="%", mode=NumberSelectorMode.SLIDER)
            )
        fields[vol.Required("enabled", default=values["enabled"])] = BooleanSelector()
        if self._slot is not None:
            fields[vol.Required("delete", default=False)] = BooleanSelector()
        return self.async_show_form(
            step_id="schedule_slot",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={"error": message},
        )

    async def async_step_web_password(self, user_input: dict | None = None) -> FlowResult:
        """Passwort der Weboberfläche, damit Home Assistant geschützte Module aktualisieren kann."""
        if user_input is not None:
            options = {k: v for k, v in self.config_entry.options.items() if k != CONF_WEB_PASSWORD}
            if password := user_input.get(CONF_WEB_PASSWORD):
                options[CONF_WEB_PASSWORD] = password
            return self.async_create_entry(title="", data=options)
        schema = vol.Schema(
            {vol.Optional(CONF_WEB_PASSWORD): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
        )
        return self.async_show_form(step_id="web_password", data_schema=schema)

    async def async_step_mapping(self, user_input: dict | None = None) -> FlowResult:
        """Übersicht: jeder Eingangskanal links, Zielgerät rechts. Vergleichen und anpassen."""
        own = self._own_module()
        if own is None or not own.channels:
            return self.async_abort(reason="no_channels")
        bindings = self._bindings()
        scope = _target_modules(self.hass, own.key, bindings)
        is_simple = lambda b: b["mode"] == "single" and b["action"] in ("toggle", "open", "close") and len(b["targets"]) == 1
        own_numbers = {c.number for c in own.channels}

        if user_input is not None:
            kept = [b for b in bindings if not (b["channel"] in own_numbers and is_simple(b))]
            new = []
            for channel in own.channels:
                value = user_input.get(f"c{channel.number}", NONE)
                if value != NONE:
                    target = _parse_target(value)
                    new.append(
                        make_binding(channel.number, "single", action_for(channel.number, target["kind"], not is_ir(own.key)), [target])
                    )
            return self.async_create_entry(title="", data={**self.config_entry.options, "bindings": kept + new})

        current = {
            b["channel"]: _target_value(b["targets"][0]["module"], b["targets"][0]["channel"], b["targets"][0]["kind"])
            for b in bindings
            if is_simple(b)
        }
        fields = {}
        for channel in own.channels:
            if channel.number in current:
                default = current[channel.number]
            else:
                suggestion = suggest_targets(channel.name, channel.area, scope)
                default = _target_value(suggestion[0][0], suggestion[0][1].number, suggestion[0][1].kind) if suggestion else NONE
            fields[vol.Optional(f"c{channel.number}", default=default)] = SelectSelector(
                SelectSelectorConfig(
                    options=[SelectOptionDict(value=NONE, label="keine Zuordnung")] + _target_options(scope),
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        return self.async_show_form(
            step_id="mapping",
            data_schema=vol.Schema(fields),
            description_placeholders={"channels": _overview_table(own, scope, _target_options(scope), current)},
        )

    async def async_step_add_channel(self, user_input: dict | None = None) -> FlowResult:
        """Taster-Kanal und Modus wählen."""
        own = self._own_module()
        if own is None or not own.channels:
            return self.async_abort(reason="no_channels")
        if user_input is not None:
            self._channel = int(user_input["channel"])
            self._mode = user_input["mode"]
            self._partner = None
            if self._mode == "kombi":
                return await self.async_step_partner()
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
                        options=[SelectOptionDict(value=m, label=m) for m in (IR_MODES if is_ir(own.key) else MODES)],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="add_channel", data_schema=schema)

    async def async_step_partner(self, user_input: dict | None = None) -> FlowResult:
        """Kombi: den zweiten Taster wählen."""
        own = self._own_module()
        others = [c for c in own.channels if c.number != self._channel] if own else []
        if not others:
            return self.async_abort(reason="no_channels")
        if user_input is not None:
            self._partner = int(user_input["partner"])
            return await self.async_step_add_targets()
        schema = vol.Schema(
            {
                vol.Required("partner"): SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=str(c.number), label=f"Kanal {c.number}: {c.name}") for c in others]
                    )
                )
            }
        )
        return self.async_show_form(step_id="partner", data_schema=schema)

    async def async_step_add_targets(self, user_input: dict | None = None) -> FlowResult:
        """Ziele und Aktion wählen. Vorschläge nach Name und Raum sind vorausgewählt."""
        errors: dict[str, str] = {}
        own = self._own_module()
        modules = _target_modules(self.hass, own.key)
        source = next(c for c in own.channels if c.number == self._channel)
        if user_input is not None:
            targets = [_parse_target(v) for v in user_input["targets"]]
            try:
                binding = make_binding(self._channel, self._mode, user_input["action"], targets, self._partner)
            except ValueError:
                hold_kombi = self._mode == "kombi" and user_input["action"] in HOLD_RUN_ACTIONS
                errors["action"] = "kombi_hold" if hold_kombi else "action_mismatch"
            else:
                bindings = self._bindings() + [binding]
                return self.async_create_entry(title="", data={**self.config_entry.options, "bindings": bindings})

        suggested = [
            _target_value(key, ch.number, ch.kind)
            for key, ch in suggest_targets(source.name, source.area, modules)[:3]
        ]
        if user_input is not None:
            # Nach einem Fehler die Eingaben behalten
            suggested = user_input["targets"]
        schema = vol.Schema(
            {
                vol.Required("targets", default=suggested): SelectSelector(
                    SelectSelectorConfig(options=_target_options(modules), multiple=True, mode=SelectSelectorMode.DROPDOWN)
                ),
                vol.Required("action", default=(user_input or {}).get("action", "toggle")): SelectSelector(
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
                        options=[SelectOptionDict(value=str(i), label=_describe(b)) for i, b in enumerate(bindings)]
                    )
                )
            }
        )
        return self.async_show_form(step_id="remove", data_schema=schema)

    def _own_module(self):
        """Das Modul dieses Eintrags (der Taster)."""
        for module in async_find_modules(self.hass):
            if module.key == input_key(self.config_entry.unique_id or ""):
                return module
        return None


def _slot_from_form(form: dict) -> dict:
    """Eingaben des Dialogs in die Schreibweise des Geräts bringen."""
    channel, action = form["target"].split("|")
    slot = {
        "on": form["enabled"],
        "d": sum(1 << int(d) for d in form["days"]),
        "t": form["time"],
        "c": int(channel),
        "a": action,
    }
    if action in WITH_VALUE:
        slot["v"] = form.get("position")
    return slot


def _describe(binding: dict) -> str:
    targets = ", ".join(f"{t['module']} Kanal {t['channel']}" for t in binding["targets"])
    partner = f" + {binding['partner']}" if "partner" in binding else ""
    return f"Kanal {binding['channel']}{partner} {binding['mode']} -> {binding['action']}: {targets}"
