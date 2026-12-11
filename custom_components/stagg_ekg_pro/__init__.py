"""The Fellow Stagg EKG Pro integration: local control of the kettle, with the library's safety checks."""

from __future__ import annotations

from pathlib import Path

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from stagg_ekg_pro import Kettle

from .const import CARD_FILE, CARD_URL_BASE, DOMAIN, LOGGER
from .coordinator import StaggConfigEntry, StaggCoordinator

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.WATER_HEATER,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
VERSION = "0.1.0"  # keep in step with manifest.json; used to refresh browsers' cached cards


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard cards and load them on every dashboard, so they need no manual setup."""
    if hass.http is None:  # no web server, e.g. in some tests
        return True
    from homeassistant.components.frontend import add_extra_js_url
    from homeassistant.components.http import StaticPathConfig

    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL_BASE, str(Path(__file__).parent / "frontend"), cache_headers=False)]
    )
    add_extra_js_url(hass, f"{CARD_URL_BASE}/{CARD_FILE}?v={VERSION}")
    LOGGER.debug("Registered dashboard cards at %s/%s", CARD_URL_BASE, CARD_FILE)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: StaggConfigEntry) -> bool:
    kettle = Kettle(entry.data[CONF_HOST], session=async_get_clientsession(hass))
    coordinator = StaggCoordinator(hass, entry, kettle)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: StaggConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
