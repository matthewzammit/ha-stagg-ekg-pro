"""Settings with a fixed set of choices: hold time, units, clock display and language."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from stagg_ekg_pro import ClockMode, Kettle, Language, Settings, Units
from stagg_ekg_pro.record import HOLD_CHOICES

from .coordinator import StaggConfigEntry, StaggCoordinator
from .entity import StaggEntity

LANGUAGES = {
    "english": Language.ENGLISH,
    "french": Language.FRENCH,
    "spanish": Language.SPANISH,
    "chinese_simplified": Language.CHINESE_SIMPLIFIED,
    "chinese_traditional": Language.CHINESE_TRADITIONAL,
}
CLOCK_MODES = {"off": ClockMode.OFF, "digital": ClockMode.DIGITAL, "analog": ClockMode.ANALOG}
UNITS = {"celsius": Units.CELSIUS, "fahrenheit": Units.FAHRENHEIT}


@dataclass(frozen=True, kw_only=True)
class StaggSelectDescription(SelectEntityDescription):
    current: Callable[[Settings], str | None]
    select: Callable[[Kettle, str], Awaitable[Settings]]


def _key_for(mapping: dict, value: object) -> str | None:
    return next((key for key, member in mapping.items() if member == value), None)


SELECTS: tuple[StaggSelectDescription, ...] = (
    StaggSelectDescription(
        key="hold_time",
        options=[str(m) for m in HOLD_CHOICES],
        current=lambda s: str(s.hold_minutes),
        select=lambda k, o: k.set_hold(int(o)),
    ),
    StaggSelectDescription(
        key="units",
        options=list(UNITS),
        current=lambda s: _key_for(UNITS, s.units),
        select=lambda k, o: k.set_units(UNITS[o]),
    ),
    StaggSelectDescription(
        key="clock_display",
        options=list(CLOCK_MODES),
        current=lambda s: _key_for(CLOCK_MODES, s.clock_mode),
        select=lambda k, o: k.set_clock_mode(CLOCK_MODES[o]),
    ),
    StaggSelectDescription(
        key="language",
        options=list(LANGUAGES),
        current=lambda s: _key_for(LANGUAGES, s.language),
        select=lambda k, o: k.set_language(LANGUAGES[o]),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: StaggConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(StaggSelect(entry.runtime_data, d) for d in SELECTS)


class StaggSelect(StaggEntity, SelectEntity):
    entity_description: StaggSelectDescription
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: StaggCoordinator, description: StaggSelectDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def current_option(self) -> str | None:
        settings = self.coordinator.data.settings
        return self.entity_description.current(settings) if settings else None

    async def async_select_option(self, option: str) -> None:
        await self._write(lambda: self.entity_description.select(self.coordinator.kettle, option))
