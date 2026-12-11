"""Set the kettle's clock to Home Assistant's time."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import StaggConfigEntry, StaggCoordinator
from .entity import StaggEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: StaggConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([StaggSyncClock(entry.runtime_data)])


class StaggSyncClock(StaggEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: StaggCoordinator) -> None:
        super().__init__(coordinator, "sync_clock")

    async def async_press(self) -> None:
        now = dt_util.now()  # Home Assistant's time zone, not the server's
        await self._write(lambda: self.coordinator.kettle.sync_clock(now.replace(tzinfo=None)))
