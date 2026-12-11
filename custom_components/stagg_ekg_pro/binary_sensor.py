"""On its base, and heating."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import KettleData, StaggConfigEntry, StaggCoordinator
from .entity import StaggEntity


@dataclass(frozen=True, kw_only=True)
class StaggBinaryDescription(BinarySensorEntityDescription):
    value: Callable[[KettleData], bool]


BINARY_SENSORS: tuple[StaggBinaryDescription, ...] = (
    StaggBinaryDescription(key="on_base", value=lambda d: d.status.on_base),
    StaggBinaryDescription(
        key="heating", device_class=BinarySensorDeviceClass.RUNNING, value=lambda d: d.status.active
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: StaggConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(StaggBinarySensor(entry.runtime_data, d) for d in BINARY_SENSORS)


class StaggBinarySensor(StaggEntity, BinarySensorEntity):
    entity_description: StaggBinaryDescription

    def __init__(self, coordinator: StaggCoordinator, description: StaggBinaryDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool:
        return self.entity_description.value(self.coordinator.data)
