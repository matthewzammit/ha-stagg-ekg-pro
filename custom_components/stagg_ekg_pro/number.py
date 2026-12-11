"""Numeric settings: chime volume and altitude."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import EntityCategory, UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from stagg_ekg_pro import Kettle, Settings
from stagg_ekg_pro.record import ALTITUDE_MAX_M, ALTITUDE_STEP_M

from .coordinator import StaggConfigEntry, StaggCoordinator
from .entity import StaggEntity


@dataclass(frozen=True, kw_only=True)
class StaggNumberDescription(NumberEntityDescription):
    current: Callable[[Settings], float]
    write: Callable[[Kettle, float], Awaitable[Settings]]


NUMBERS: tuple[StaggNumberDescription, ...] = (
    StaggNumberDescription(
        key="chime_volume",
        native_min_value=0,
        native_max_value=10,
        native_step=1,
        mode=NumberMode.SLIDER,
        current=lambda s: s.chime_volume,
        write=lambda k, v: k.set_chime(int(v)),
    ),
    StaggNumberDescription(
        key="altitude",
        native_min_value=0,
        native_max_value=ALTITUDE_MAX_M,
        native_step=ALTITUDE_STEP_M,
        native_unit_of_measurement=UnitOfLength.METERS,
        mode=NumberMode.BOX,
        current=lambda s: s.altitude_m,
        write=lambda k, v: k.set_altitude(int(v)),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: StaggConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(StaggNumber(entry.runtime_data, d) for d in NUMBERS)


class StaggNumber(StaggEntity, NumberEntity):
    entity_description: StaggNumberDescription
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: StaggCoordinator, description: StaggNumberDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        settings = self.coordinator.data.settings
        return self.entity_description.current(settings) if settings else None

    async def async_set_native_value(self, value: float) -> None:
        await self._write(lambda: self.entity_description.write(self.coordinator.kettle, value))
