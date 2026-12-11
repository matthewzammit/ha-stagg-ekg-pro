"""Setup, entities and their states."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er


async def test_setup_creates_entities(hass: HomeAssistant, setup_entry) -> None:
    assert setup_entry.state is ConfigEntryState.LOADED
    ids = {e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), setup_entry.entry_id)}
    print(sorted(ids))
    assert "water_heater.stagg_ekg_pro" in ids


async def test_initial_states(hass: HomeAssistant, setup_entry) -> None:
    kettle = hass.states.get("water_heater.stagg_ekg_pro")
    assert kettle.state == "off"
    assert kettle.attributes["temperature"] == 85.0
    assert kettle.attributes["current_temperature"] == 22.0
    assert hass.states.get("sensor.stagg_ekg_pro_water_temperature").state == "22.0"
    assert hass.states.get("sensor.stagg_ekg_pro_state").state == "off"
    assert hass.states.get("sensor.stagg_ekg_pro_water").state == "unknown"
    assert hass.states.get("binary_sensor.stagg_ekg_pro_on_base").state == "on"
    assert hass.states.get("select.stagg_ekg_pro_hold_time").state == "15"
    assert hass.states.get("switch.stagg_ekg_pro_pre_boil").state == "off"


async def test_unload(hass: HomeAssistant, setup_entry) -> None:
    assert await hass.config_entries.async_unload(setup_entry.entry_id)
    assert setup_entry.state is ConfigEntryState.NOT_LOADED
