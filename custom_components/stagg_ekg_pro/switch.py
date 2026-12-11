"""Pre-boil: boil first, then cool to the target (useful with unfiltered water)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import StaggConfigEntry, StaggCoordinator
from .entity import StaggEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: StaggConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([StaggPreBoil(entry.runtime_data)])


class StaggPreBoil(StaggEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: StaggCoordinator) -> None:
        super().__init__(coordinator, "pre_boil")

    @property
    def is_on(self) -> bool | None:
        settings = self.coordinator.data.settings
        return settings.pre_boil if settings else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._write(lambda: self.coordinator.kettle.set_pre_boil(True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._write(lambda: self.coordinator.kettle.set_pre_boil(False))
