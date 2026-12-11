"""Base entity for the Fellow Stagg EKG Pro integration."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TypeVar

from homeassistant.const import CONF_HOST
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from stagg_ekg_pro import CommandUncertainError, KettleError, SafetyError, Settings

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import StaggCoordinator

T = TypeVar("T")


class StaggEntity(CoordinatorEntity[StaggCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: StaggCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        # The entry ID never changes; the entry's unique ID can (an IP address until discovery
        # replaces it with the kettle's network name).
        device_id = entry.entry_id
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_translation_key = key
        firmware = coordinator.firmware
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer=MANUFACTURER,
            model=MODEL,
            name=MODEL,
            sw_version=firmware.version if firmware else None,
            configuration_url=f"http://{entry.data[CONF_HOST]}/",
        )

    async def _call(self, action: Callable[[], Awaitable[T]]) -> T:
        """Run a kettle call, turning library errors into errors Home Assistant shows the user."""
        try:
            return await action()
        except SafetyError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="refused",
                translation_placeholders={"reason": str(err)},
            ) from err
        except CommandUncertainError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="unconfirmed",
                translation_placeholders={"reason": str(err)},
            ) from err
        except KettleError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"reason": str(err)},
            ) from err

    async def _write(self, action: Callable[[], Awaitable[Settings]]) -> None:
        """Change a setting (the library reads it back to confirm) and update every entity."""
        self.coordinator.settings_changed(await self._call(action))
