"""Anlegen und Löschen einer Ereignis-Entität darf keinen Tastendruck auslösen, ein echter Druck schon."""

from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.xtreme_house.binding import branch_conditions, event_trigger

EVENT = "event.eingang_1_doppel"


async def test_entity_added_or_removed_is_no_press(hass):
    calls = async_mock_service(hass, "test", "gedrueckt")
    trigger = {**event_trigger(EVENT), "id": "ch01_double"}
    branch = {"conditions": branch_conditions("ch01_double", trigger), "sequence": [{"action": "test.gedrueckt"}]}
    assert await async_setup_component(
        hass, "automation", {"automation": {"alias": "x", "triggers": [trigger], "actions": [{"choose": [branch]}]}}
    )
    await hass.async_block_till_done()

    async def state(value):
        if value is None:
            hass.states.async_remove(EVENT)
        else:
            hass.states.async_set(EVENT, value)
        await hass.async_block_till_done()
        return len(calls)

    assert await state("2026-12-24T12:00:00+00:00") == 0  # neu angelegt
    assert await state("2026-12-24T12:00:01+00:00") == 1  # Druck
    assert await state("unavailable") == 1
    assert await state("2026-12-24T12:00:01+00:00") == 1
    assert await state("2026-12-24T12:00:02+00:00") == 2  # Druck
    assert await state(None) == 2  # gelöscht
