"""Readings: water temperature, what the kettle is doing, the water guess, and how the last heat went."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from stagg_ekg_pro import State

from .const import HEAT_OUTCOMES
from .coordinator import KettleData, StaggConfigEntry, StaggCoordinator
from .entity import StaggEntity

KETTLE_STATES = {
    State.OFF: "off",
    State.STANDBY: "standby",
    State.HEAT: "heating",
    State.STARTUP_TO_TEMP: "heating",
    State.PRE_BOIL: "pre_boil",
    State.HOLD: "holding",
    State.NO_WATER: "no_water",
    State.FAIL: "fault",
    State.OTA: "updating",
    State.UNKNOWN: "unknown",
}


@dataclass(frozen=True, kw_only=True)
class StaggSensorDescription(SensorEntityDescription):
    value: Callable[[KettleData], Any]
    attributes: Callable[[KettleData], dict[str, Any]] | None = None


SENSORS: tuple[StaggSensorDescription, ...] = (
    StaggSensorDescription(
        key="water_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        value=lambda d: d.status.temperature_c,  # None while the kettle is off its base
    ),
    StaggSensorDescription(
        key="kettle_state",
        device_class=SensorDeviceClass.ENUM,
        options=sorted(set(KETTLE_STATES.values())),
        value=lambda d: KETTLE_STATES.get(d.status.state, "unknown"),
        attributes=lambda d: {"raw_state": d.status.raw_state},
    ),
    StaggSensorDescription(
        key="water",
        device_class=SensorDeviceClass.ENUM,
        options=["present", "unknown", "likely_empty"],
        value=lambda d: d.water,
        attributes=lambda d: {"estimate_litres": d.water_estimate_l},
    ),
    StaggSensorDescription(
        key="last_heat",
        device_class=SensorDeviceClass.ENUM,
        options=HEAT_OUTCOMES,
        value=lambda d: d.heat.state,
        attributes=lambda d: {
            "message": d.heat.message,
            "target_temperature": d.heat.target_c,
            "reason": d.heat.reason,
            "water_estimate_litres": d.heat.water_estimate_l,
        },
    ),
    StaggSensorDescription(
        key="heater_output",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.status.heater_pwm,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: StaggConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(StaggSensor(entry.runtime_data, description) for description in SENSORS)


class StaggSensor(StaggEntity, SensorEntity):
    entity_description: StaggSensorDescription

    def __init__(self, coordinator: StaggCoordinator, description: StaggSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attributes is None:
            return None
        return self.entity_description.attributes(self.coordinator.data)
