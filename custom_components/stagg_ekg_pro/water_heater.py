"""The kettle as a water heater: on/off and a target temperature, so voice and automations work."""

from __future__ import annotations

from typing import Any

from homeassistant.components.water_heater import WaterHeaterEntity, WaterHeaterEntityFeature
from homeassistant.const import ATTR_TEMPERATURE, PRECISION_HALVES, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from stagg_ekg_pro.safety import TARGET_MAX_C, TARGET_MIN_C

from .coordinator import StaggConfigEntry, StaggCoordinator
from .entity import StaggEntity

# Home Assistant 2026.12 renamed the temperature properties to native_*; support both.
NATIVE_TEMPERATURES = hasattr(WaterHeaterEntity, "native_current_temperature")

OP_OFF = "off"
OP_HEAT = "heat"


async def async_setup_entry(
    hass: HomeAssistant, entry: StaggConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([StaggWaterHeater(entry.runtime_data)])


class StaggWaterHeater(StaggEntity, WaterHeaterEntity):
    _attr_name = None  # the device itself: "Stagg EKG Pro"
    _attr_precision = PRECISION_HALVES
    _attr_min_temp = TARGET_MIN_C
    _attr_operation_list = [OP_OFF, OP_HEAT]
    _attr_supported_features = (
        WaterHeaterEntityFeature.TARGET_TEMPERATURE
        | WaterHeaterEntityFeature.ON_OFF
        | WaterHeaterEntityFeature.OPERATION_MODE
    )

    def __init__(self, coordinator: StaggCoordinator) -> None:
        super().__init__(coordinator, "kettle")

    @property
    def max_temp(self) -> float:
        """The kettle's own maximum: boiling at its altitude setting, such as 99.5 °C at 120 m."""
        settings = self.coordinator.data.settings
        return settings.max_target_c if settings else TARGET_MAX_C

    @property
    def _target_c(self) -> float:
        # A target set on the kettle to "boil" can sit a fraction above the last half degree.
        return min(self.coordinator.data.status.target_c, self.max_temp)

    @property
    def current_operation(self) -> str:
        return OP_HEAT if self.coordinator.data.status.active else OP_OFF

    if NATIVE_TEMPERATURES:
        _attr_native_temperature_unit = UnitOfTemperature.CELSIUS

        @property
        def native_current_temperature(self) -> float | None:
            return self.coordinator.data.status.temperature_c

        @property
        def native_target_temperature(self) -> float | None:
            return self._target_c

    else:
        _attr_temperature_unit = UnitOfTemperature.CELSIUS

        @property
        def current_temperature(self) -> float | None:
            return self.coordinator.data.status.temperature_c

        @property
        def target_temperature(self) -> float | None:
            return self._target_c

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        return {
            "kettle_state": data.status.raw_state,
            "on_base": data.status.on_base,
            "water": data.water,
            "last_heat": data.heat.state,
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        if (target := kwargs.get(ATTR_TEMPERATURE)) is not None:
            await self._write(lambda: self.coordinator.kettle.set_target(float(target)))
        if kwargs.get("operation_mode") is not None:
            await self.async_set_operation_mode(kwargs["operation_mode"])

    async def async_set_operation_mode(self, operation_mode: str) -> None:
        if operation_mode == OP_HEAT:
            await self.async_turn_on()
        else:
            await self.async_turn_off()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Heat to the current target with the safety watchdog running."""
        await self.coordinator.async_start_heat()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_stop()
