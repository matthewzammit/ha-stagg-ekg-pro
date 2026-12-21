"""Heating, stopping and settings through Home Assistant, against the simulated kettle."""

from __future__ import annotations

import asyncio

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.stagg_ekg_pro.const import EVENT_HEAT_FINISHED

KETTLE = "water_heater.stagg_ekg_pro"


async def wait_for(hass: HomeAssistant, entity_id: str, state: str, timeout: float = 20) -> None:
    async def poll() -> None:
        while hass.states.get(entity_id).state != state:
            await asyncio.sleep(0.05)

    await asyncio.wait_for(poll(), timeout)


async def test_turn_on_heats_to_target_and_reports(hass: HomeAssistant, setup_entry, fake) -> None:
    events = async_capture_events(hass, EVENT_HEAT_FINISHED)
    await hass.services.async_call(
        "water_heater", "set_temperature", {"entity_id": KETTLE, "temperature": 50}, blocking=True
    )
    assert fake.target_c == pytest.approx(50, abs=0.6)
    await hass.services.async_call("water_heater", "turn_on", {"entity_id": KETTLE}, blocking=True)
    assert hass.states.get(KETTLE).state == "heat"
    await wait_for(hass, "sensor.stagg_ekg_pro_last_heat", "reached")
    assert hass.states.get("sensor.stagg_ekg_pro_water").state == "present"
    assert events and events[-1].data["outcome"] == "reached"


async def test_maximum_follows_the_kettles_altitude(hass: HomeAssistant, setup_entry, fake) -> None:
    assert hass.states.get(KETTLE).attributes["max_temp"] == 100
    await hass.services.async_call(
        "number", "set_value", {"entity_id": "number.stagg_ekg_pro_altitude", "value": 1500}, blocking=True
    )
    assert hass.states.get(KETTLE).attributes["max_temp"] == 94.5
    await hass.services.async_call(
        "water_heater", "set_temperature", {"entity_id": KETTLE, "temperature": 100}, blocking=True
    )
    await setup_entry.runtime_data.async_refresh()
    assert hass.states.get(KETTLE).attributes["temperature"] == pytest.approx(94.5, abs=0.3)


async def test_boiling_below_the_target_switches_off(hass: HomeAssistant, setup_entry, fake) -> None:
    fake.boil_reading_c, fake.temperature_c = 97.8, 80
    await hass.services.async_call(
        "water_heater", "set_temperature", {"entity_id": KETTLE, "temperature": 100}, blocking=True
    )
    await hass.services.async_call("water_heater", "turn_on", {"entity_id": KETTLE}, blocking=True)
    await wait_for(hass, "sensor.stagg_ekg_pro_last_heat", "reached")
    assert "Boiled at 97.8" in hass.states.get("sensor.stagg_ekg_pro_last_heat").attributes["message"]
    assert fake.state == "S_Off"


async def test_turn_off_mid_heat(hass: HomeAssistant, setup_entry, fake) -> None:
    await hass.services.async_call("water_heater", "turn_on", {"entity_id": KETTLE}, blocking=True)
    await hass.services.async_call("water_heater", "turn_off", {"entity_id": KETTLE}, blocking=True)
    await hass.async_block_till_done()
    assert fake.state == "S_Off"
    assert hass.states.get("sensor.stagg_ekg_pro_last_heat").state == "stopped"


async def test_refuses_off_base_and_sends_nothing(hass: HomeAssistant, setup_entry, fake) -> None:
    fake.on_base = False
    with pytest.raises(ServiceValidationError, match="off its base"):
        await hass.services.async_call("water_heater", "turn_on", {"entity_id": KETTLE}, blocking=True)
    assert fake.state == "S_Off"
    assert hass.states.get("sensor.stagg_ekg_pro_last_heat").state == "refused"


async def test_dry_kettle_is_stopped(hass: HomeAssistant, setup_entry, fake) -> None:
    fake.water_litres = 0.0
    fake.time_scale = 1
    await hass.services.async_call("water_heater", "turn_on", {"entity_id": KETTLE}, blocking=True)
    await wait_for(hass, "sensor.stagg_ekg_pro_last_heat", "safety_stop", timeout=60)
    assert fake.state in ("S_Off", "S_NoWater")
    assert hass.states.get("sensor.stagg_ekg_pro_water").state == "likely_empty"


@pytest.mark.parametrize(
    ("domain", "service", "entity", "data", "check"),
    [
        (
            "select",
            "select_option",
            "select.stagg_ekg_pro_hold_time",
            {"option": "30"},
            lambda f: f.hold_minutes == 30,
        ),
        (
            "select",
            "select_option",
            "select.stagg_ekg_pro_units",
            {"option": "fahrenheit"},
            lambda f: not f.units_celsius,
        ),
        ("number", "set_value", "number.stagg_ekg_pro_chime_volume", {"value": 2}, lambda f: f.chime == 2),
        (
            "number",
            "set_value",
            "number.stagg_ekg_pro_altitude",
            {"value": 420},
            lambda f: f.altitude_m == 420,
        ),
        ("switch", "turn_on", "switch.stagg_ekg_pro_pre_boil", {}, lambda f: f.pre_boil),
        ("button", "press", "button.stagg_ekg_pro_sync_clock", {}, lambda f: True),
    ],
)
async def test_settings(hass: HomeAssistant, setup_entry, fake, domain, service, entity, data, check) -> None:
    await hass.services.async_call(domain, service, {"entity_id": entity, **data}, blocking=True)
    assert check(fake)
