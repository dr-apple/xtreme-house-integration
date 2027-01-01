"""Entity-IDs folgen Raum und Name des Geräts.

Home Assistant vergibt eine ID nur beim ersten Anmelden und übernimmt spätere Namen und Räume nicht.
Umbenannt wird nur, was noch die automatisch vergebene ID trägt. Von Hand umbenannte IDs werden in den eigenen
Verknüpfungen und Automationen nachgezogen, egal zu welchem Gerät sie gehören. Steckt eine ID schon in einer fremden
Automation, einem Skript oder einem Dashboard, bleibt sie und es gibt nur einen Hinweis.
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.storage import Store

from .automations import module_automation_id, rename_in_module
from .const import DOMAIN, SYNC_LOCK
from .discovery import async_own_devices
from .firmware import input_key
from .grouping import MANUFACTURER, entity_channel
from .naming import find_ids, matches, object_id, replace_ids

_LOGGER = logging.getLogger(__name__)

WAIT_S = 10  # ein Gerät meldet seine Entitäten nacheinander, erst danach umbenennen
MAX_FILE = 5_000_000
_SKIP_DIRS = ("custom_components", "esphome", "blueprints", "www", "themes", "deps", "tts")
_DEVICE_KEYS = {"name", "name_by_user", "area_id"}
_ENTITY_KEYS = {"name", "original_name", "area_id", "device_id"}


class EntityIds:
    """Hält die Entity-IDs aller xtreme-house-Geräte passend zu Raum und Name."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store = Store(hass, 1, f"{DOMAIN}.entity_ids")
        self._data: dict | None = None
        self._seen: dict[str, str] = {}  # zuletzt vom Gerät gemeldeter Raum je MQTT-Kennung
        self._where: dict[tuple[str, str], tuple[str, str | None]] = {}  # (Domäne, unique_id) -> gemeldetes Gerät, Name
        self._kept: set[str] = set()  # Firmware-IDs, die schon benutzt werden und deshalb bleiben
        self._lock = asyncio.Lock()
        self._debounce = Debouncer(hass, _LOGGER, cooldown=WAIT_S, immediate=False, function=self.async_run)
        self._renamed: dict[str, str] = {}  # umbenannte IDs, die in den eigenen Verknüpfungen noch nachzuziehen sind
        self._follow = Debouncer(hass, _LOGGER, cooldown=WAIT_S, immediate=False, function=self.async_follow)

    @callback
    def async_start(self) -> None:
        """Nach dem Start von Home Assistant loslegen."""
        if self.hass.state is CoreState.running:
            self.hass.async_create_task(self._begin())
        else:
            self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, self._begin)

    async def _begin(self, _event: Event | None = None) -> None:
        await self.async_run()
        self.hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._changed(_DEVICE_KEYS))
        self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._changed(_ENTITY_KEYS))
        self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._id_changed)
        self.hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, self._changed(None))
        await self._listen_rooms()

    def _changed(self, keys: set[str] | None):
        @callback
        def _on_event(event: Event) -> None:
            if event.data["action"] == "remove":
                return
            if keys and event.data["action"] == "update" and not keys & set(event.data.get("changes", {})):
                return
            self._debounce.async_schedule_call()

        return _on_event

    @callback
    def _id_changed(self, event: Event) -> None:
        """Umbenannte Entity-ID merken. Mehrere Schritte hintereinander zählen als einer."""
        old, new = event.data.get("old_entity_id"), event.data["entity_id"]
        if event.data["action"] != "update" or not old:
            return
        self._renamed = {k: new if v == old else v for k, v in self._renamed.items()}
        self._renamed.setdefault(old, new)
        self._renamed = {k: v for k, v in self._renamed.items() if k != v}
        self._follow.async_schedule_call()

    async def async_follow(self) -> None:
        """Von Hand umbenannte IDs in den eigenen Verknüpfungen und Automationen übernehmen."""
        async with self._lock:
            renames, self._renamed = self._renamed, {}
            # Trägt inzwischen eine andere Entität die alte ID, ist diese gemeint (Gerät getauscht)
            registry = er.async_get(self.hass)
            renames = {k: v for k, v in renames.items() if registry.async_get(k) is None and self.hass.states.get(k) is None}
            if not renames:
                return
            entries = [e for e in self.hass.config_entries.async_entries(DOMAIN) if e.unique_id]
            own = {module_automation_id(input_key(e.unique_id)) for e in entries}
            configs = [
                getattr(a, "raw_config", None) for a in getattr(self.hass.data.get("automation"), "entities", ()) if a.unique_id in own
            ]
            ids = set(renames)
            in_auto = bool(find_ids(json.dumps(configs, default=str, ensure_ascii=False), ids))
            linked = [[e.options.get("bindings"), e.options.get("written")] for e in entries]
            if not in_auto and not find_ids(json.dumps(linked, default=str, ensure_ascii=False), ids):
                return
            try:
                await self._update_own(renames, in_auto)
            except Exception:  # die ID hat der Nutzer gewählt, sie bleibt
                _LOGGER.exception("Umbenannte Entity-IDs konnten nicht übernommen werden: %s", renames)
                return
            _LOGGER.info("Umbenannte Entity-IDs übernommen: %s", renames)

    async def _listen_rooms(self) -> None:
        """Den Raum mitlesen, den die Geräte anmelden. Home Assistant übernimmt ihn nur beim ersten Mal."""
        from homeassistant.components import mqtt

        entries = self.hass.config_entries.async_entries("mqtt")
        prefix = next((p for e in entries if (p := {**e.data, **e.options}.get("discovery_prefix"))), "homeassistant")

        @callback
        def _on_message(msg) -> None:
            if MANUFACTURER not in str(msg.payload):
                return
            try:
                config = json.loads(msg.payload)
                device = config["device"]
                idents, room = device["identifiers"], str(device.get("suggested_area") or "")
            except (ValueError, KeyError, TypeError):
                return
            idents = [idents] if isinstance(idents, str) else idents
            if idents and config.get("unique_id") and config.get("has_entity_name") and "name" in config:
                place = (msg.topic.removeprefix(f"{prefix}/").split("/")[0], config["unique_id"])
                if self._where.get(place) != (idents[0], config["name"]):
                    self._where[place] = (idents[0], config["name"])
                    self._debounce.async_schedule_call()
            for ident in idents:
                if room and self._seen.get(ident) != room:
                    self._seen[ident] = room
                    self._debounce.async_schedule_call()

        try:
            await mqtt.async_subscribe(self.hass, f"{prefix}/+/+/config", _on_message)
        except Exception:  # ohne Raum vom Gerät gilt weiter der in Home Assistant eingestellte
            _LOGGER.exception("Räume der Geräte können nicht mitgelesen werden")

    # ------------------------------------------------------------------ Gerät
    def _apply_devices(self) -> None:
        """Entitäten an das Gerät hängen, das ihr Modul meldet, und leere Geräte entfernen.

        Home Assistant legt ein neues Gerät zwar an, hängt vorhandene Entitäten aber erst nach einem Neustart um.
        Das alte Gerät bliebe danach leer stehen.
        """
        devreg, entreg = dr.async_get(self.hass), er.async_get(self.hass)
        own = async_own_devices(self.hass)
        old: set[str] = set()
        for (domain, uid), (ident, name) in self._where.items():
            entity_id = entreg.async_get_entity_id(domain, "mqtt", uid)
            target = own.get(ident)
            if entity_id is None or target is None:
                continue
            entry = entreg.async_get(entity_id)
            channel = entity_channel(uid)
            if channel and channel != ident and (single := own.get(channel)):
                old.add(single.id)
            if entry.device_id == target.id:
                continue
            source = devreg.async_get(entry.device_id) if entry.device_id else None
            if source is None or source.manufacturer != MANUFACTURER:
                continue
            old.add(source.id)
            entreg.async_update_entity(entity_id, device_id=target.id, original_name=name)
        for device_id in old:
            device = devreg.async_get(device_id)
            if device and device.manufacturer == MANUFACTURER and not er.async_entries_for_device(entreg, device_id, True):
                devreg.async_remove_device(device_id)

    # ------------------------------------------------------------------ Räume
    def _apply_rooms(self, data: dict) -> None:
        """Am Gerät geänderten Raum übernehmen. Einen in Home Assistant gewählten Raum nie überschreiben."""
        devreg, areareg = dr.async_get(self.hass), ar.async_get(self.hass)
        own = async_own_devices(self.hass)
        for ident, room in self._seen.items():
            known = data["rooms"].get(ident)
            device = own.get(ident)
            if known == room or device is None:
                continue
            data["rooms"][ident] = room
            area = areareg.async_get_area(device.area_id) if device.area_id else None
            if area is not None and (known is None or area.name != known):
                continue
            target = areareg.async_get_area_by_name(room) or areareg.async_create(room)
            devreg.async_update_device(device.id, area_id=target.id)

    # ------------------------------------------------------------------ Umbenennen
    def _wanted(self) -> list[tuple[er.RegistryEntry, str]]:
        """Alle eigenen Entitäten mit ihrer Wunsch-ID ohne Domäne, aktive zuerst."""
        devreg, areareg, entreg = dr.async_get(self.hass), ar.async_get(self.hass), er.async_get(self.hass)
        result = []
        for entry in entreg.entities.values():
            device = devreg.async_get(entry.device_id) if entry.device_id else None
            if device is None or device.manufacturer != MANUFACTURER:
                continue
            area_id = entry.area_id or device.area_id
            area = areareg.async_get_area(area_id) if area_id else None
            wanted = object_id(
                area.name if area else None, device.name_by_user or device.name, entry.name or entry.original_name
            )
            if wanted:
                result.append((entry, wanted))
        return sorted(result, key=lambda item: item[0].disabled_by is not None)

    async def async_run(self) -> None:
        """Neue und umbenannte Entitäten anpassen. Beim allerersten Lauf wird nur der Bestand gemerkt."""
        async with self._lock:
            first = False
            if self._data is None:
                self._data = await self._store.async_load()
                if self._data is None:
                    self._data, first = {"ids": {}, "rooms": {}}, True
            before = json.dumps(self._data, sort_keys=True)
            self._apply_devices()
            self._apply_rooms(self._data)
            ids, todo = self._data["ids"], []
            for entry, wanted in self._wanted():
                known = ids.get(entry.id)
                if known and known[1] == wanted:
                    continue
                ours = known is None or known[0] == entry.entity_id
                ids[entry.id] = [entry.entity_id if ours else known[0], wanted]
                if ours and not first and not matches(entry.entity_id, wanted):
                    todo.append((entry, wanted))
            _, used = await self._rename(todo) if todo else ({}, {})
            if used:
                self._notify(used)
            if not first:
                await self._free_firmware_ids()
            if first or json.dumps(self._data, sort_keys=True) != before:
                await self._store.async_save(self._data)

    async def _free_firmware_ids(self) -> None:
        """Die abgeschaltete Anzeige aus der Firmware war zuerst da und hält den Namen ohne Nummer. Tauschen."""
        registry, ids = er.async_get(self.hass), self._data["ids"]
        todo: dict[str, tuple[er.RegistryEntry, er.RegistryEntry]] = {}
        for config in self.hass.config_entries.async_entries(DOMAIN):
            own_id = registry.async_get_entity_id("update", DOMAIN, f"{config.unique_id}_firmware")
            old_id = registry.async_get_entity_id("update", "mqtt", f"{config.unique_id}_fw")
            if not own_id or not old_id or own_id in self._kept:
                continue
            own, old = registry.async_get(own_id), registry.async_get(old_id)
            wanted = ids.get(own.id, [None, None])[1]
            if (
                wanted
                and old.disabled_by is er.RegistryEntryDisabler.INTEGRATION
                and old_id == f"update.{wanted}"
                and matches(own_id, wanted)
                and all(ids.get(e.id, [None])[0] == e.entity_id for e in (own, old))  # nicht selbst umbenannt
            ):
                todo[own_id] = (own, old)
        if not todo:
            return
        found, in_own = await self._usages({e.entity_id for pair in todo.values() for e in pair})
        for own_id, (own, old) in todo.items():
            if {own_id, old.entity_id} & (set(found) | in_own):
                self._kept.add(own_id)
                continue
            free = registry.async_get_available_entity_id("update", old.entity_id.split(".", 1)[1])
            try:
                registry.async_update_entity(old.entity_id, new_entity_id=free)
                ids[old.id][0] = free
                registry.async_update_entity(own_id, new_entity_id=old.entity_id)
                ids[own.id][0] = old.entity_id
            except ValueError as err:
                _LOGGER.warning("%s konnte nicht in %s umbenannt werden: %s", own_id, old.entity_id, err)
                self._kept.add(own_id)

    async def async_all(self, apply: bool) -> dict:
        """Für den Dienst: den ganzen Bestand angleichen oder nur zeigen, was sich ändern würde."""
        if self._data is None:
            await self.async_run()
        async with self._lock:
            todo = [(e, w) for e, w in self._wanted() if not matches(e.entity_id, w)]
            renames, used = await self._rename(todo, apply)
            if apply:
                await self._store.async_save(self._data)
        return {"applied": apply, "renamed": renames, "used": used}

    async def _rename(self, todo: list[tuple[er.RegistryEntry, str]], apply: bool = True) -> tuple[dict, dict]:
        """Returns: ({alt: neu}, {alt: {"new": neu, "in": [Fundstellen]}} für benutzte, nicht geänderte IDs)."""
        registry = er.async_get(self.hass)
        found, own = await self._usages({entry.entity_id for entry, _ in todo})
        renames: dict[str, str] = {}
        used: dict[str, dict] = {}
        for entry, wanted in todo:
            old = entry.entity_id
            new = registry.async_get_available_entity_id(
                entry.domain, wanted, current_entity_id=old, reserved_entity_ids=set(renames.values())
            )
            if old in found:
                used[old] = {"new": new, "in": sorted(found[old])}
                continue
            if apply:
                try:
                    registry.async_update_entity(old, new_entity_id=new)
                except ValueError as err:
                    _LOGGER.warning("%s konnte nicht in %s umbenannt werden: %s", old, new, err)
                    continue
                self._data["ids"][entry.id] = [new, wanted]
            renames[old] = new
        if apply and renames:
            try:
                await self._update_own(renames, bool(own & set(renames)))
            except Exception:
                # Automation nicht schreibbar: alte IDs zurück, sonst liefe sie ins Leere
                _LOGGER.exception("Eigene Automation nicht anpassbar, Entity-IDs bleiben wie bisher")
                for old, new in renames.items():
                    entry = registry.async_update_entity(new, new_entity_id=old)
                    self._data["ids"][entry.id][0] = old
                return {}, used
            _LOGGER.info("Entity-IDs angepasst: %s", renames)
        return renames, used

    async def _update_own(self, renames: dict[str, str], automations: bool) -> None:
        """Eigene Verknüpfungen und Automationen auf die neuen IDs umstellen, sonst nichts daran ändern."""
        entries = [e for e in self.hass.config_entries.async_entries(DOMAIN) if e.unique_id]
        async with self.hass.data.setdefault(SYNC_LOCK, asyncio.Lock()):
            written = {input_key(e.unique_id): e.options.get("written", {}) for e in entries}
            if automations:
                path = self.hass.config.path("automations.yaml")
                written = await self.hass.async_add_executor_job(_rewrite, path, written, renames)
            for entry in entries:
                options = dict(entry.options)
                if "bindings" in options:
                    options["bindings"] = replace_ids(options["bindings"], renames)
                if "written" in options:
                    options["written"] = written[input_key(entry.unique_id)]
                if options != dict(entry.options):
                    self.hass.config_entries.async_update_entry(entry, options=options)
            if automations:
                await self.hass.services.async_call("automation", "reload", blocking=True)

    # ------------------------------------------------------------------ Wo wird eine ID benutzt?
    async def _usages(self, ids: set[str]) -> tuple[dict[str, set[str]], set[str]]:
        """Returns: ({ID: fremde Fundstellen}, IDs in eigenen Automationen)."""
        hass = self.hass
        own_autos = {module_automation_id(input_key(e.unique_id)) for e in hass.config_entries.async_entries(DOMAIN) if e.unique_id}
        sources: list[tuple[str, object, bool]] = []
        for domain, label in (("automation", "Automation"), ("script", "Skript")):
            for entity in getattr(hass.data.get(domain), "entities", ()):
                own = domain == "automation" and entity.unique_id in own_autos
                sources.append((f"{label} {entity.name or entity.entity_id}", getattr(entity, "raw_config", None), own))
        for url, board in getattr(hass.data.get("lovelace"), "dashboards", {}).items():
            try:
                sources.append((f"Dashboard {url or 'Übersicht'}", await board.async_load(False), False))
            except Exception:  # automatisch erzeugte Dashboards haben keine gespeicherte Konfiguration
                continue
        for entry in hass.config_entries.async_entries():
            if entry.domain != DOMAIN:
                parts = [dict(entry.data), dict(entry.options), [dict(s.data) for s in entry.subentries.values()]]
                sources.append((f"{entry.domain}: {entry.title}", parts, False))
        if "energy" in hass.config.components:
            from homeassistant.components.energy.data import async_get_manager

            sources.append(("Energie-Dashboard", (await async_get_manager(hass)).data, False))
        return await hass.async_add_executor_job(_search, hass.config.config_dir, sources, ids)

    @callback
    def _notify(self, used: dict[str, dict]) -> None:
        from homeassistant.components import persistent_notification

        lines = [f"- `{old}` → `{info['new']}` (benutzt in {', '.join(info['in'])})" for old, info in used.items()]
        persistent_notification.async_create(
            self.hass,
            "Name oder Raum haben sich geändert. Diese Entity-IDs werden schon benutzt und bleiben deshalb, "
            "bis du sie selbst umbenennst:\n\n" + "\n".join(lines),
            title="xtreme house: Entity-IDs",
            notification_id=f"{DOMAIN}_entity_ids",
        )


def _search(config_dir: str, sources: list[tuple[str, object, bool]], ids: set[str]) -> tuple[dict[str, set[str]], set[str]]:
    """Alle Quellen und die YAML-Dateien der Konfiguration nach den IDs durchsuchen (im Executor)."""
    found: dict[str, set[str]] = {}
    own_ids: set[str] = set()
    for label, content, own in sources:
        hits = find_ids(json.dumps(content, default=str, ensure_ascii=False), ids) if content else set()
        if own:
            own_ids |= hits
        else:
            for hit in hits:
                found.setdefault(hit, set()).add(label)
    root = Path(config_dir)
    files = list(root.glob("*.yaml"))
    for folder in root.iterdir():
        if folder.is_dir() and folder.name not in _SKIP_DIRS and not folder.name.startswith((".", "backup")):
            files.extend(folder.rglob("*.yaml"))
    for file in files:
        if file == root / "automations.yaml":  # steht schon über die geladenen Automationen in der Liste
            continue
        try:
            if file.stat().st_size > MAX_FILE:
                continue
            text = file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for hit in find_ids(text, ids):
            found.setdefault(hit, set()).add(str(file.relative_to(root)))
    return found, own_ids


def _rewrite(path: str, written: dict[str, dict], renames: dict[str, str]) -> dict[str, dict]:
    """Die eigenen Automationen in automations.yaml auf neue IDs umstellen (im Executor)."""
    from homeassistant.util.file import write_utf8_file_atomic
    from homeassistant.util.yaml import dump, load_yaml

    existing = load_yaml(path)
    if not isinstance(existing, list):
        return written
    merged, result = existing, {}
    for uid, state in written.items():
        merged, result[uid] = rename_in_module(merged, uid, state, renames)
    if merged != existing:
        write_utf8_file_atomic(path, dump(merged))
    return result
