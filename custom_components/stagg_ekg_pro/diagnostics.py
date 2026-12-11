"""Diagnostics download: what the kettle reported, with its address left out."""

from __future__ import annotations

import dataclasses
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from .coordinator import StaggConfigEntry


def _plain(value: Any) -> Any:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {k: _plain(v) for k, v in dataclasses.asdict(value).items() if k != "raw"}
    if hasattr(value, "value") and not isinstance(value, (int, float, str)):
        return value.value
    return value


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: StaggConfigEntry) -> dict[str, Any]:
    coordinator = entry.runtime_data
    data = coordinator.data
    return {
        "entry": async_redact_data(dict(entry.data), {CONF_HOST}),
        "firmware": coordinator.firmware.version if coordinator.firmware else None,
        "status": _plain(data.status),
        "settings": _plain(data.settings) if data.settings else None,
        "settings_record_hex": data.settings.raw.hex() if data.settings else None,
        "water": data.water,
        "last_heat": _plain(data.heat),
    }
