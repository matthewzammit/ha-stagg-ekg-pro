"""Setup for the Fellow Stagg EKG Pro: found automatically on the network, or added by IP address."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from stagg_ekg_pro import Kettle, KettleError, UnsupportedFirmwareError

from .const import DOMAIN, LOGGER, MODEL

HOST_SCHEMA = vol.Schema({vol.Required(CONF_HOST): str})


def _unique_id_from_hostname(hostname: str) -> str | None:
    """'EKG-fa-19-44.local.' -> 'ekg-fa-19-44'. The suffix is the end of the kettle's MAC address."""
    name = hostname.rstrip(".").removesuffix(".local").lower()
    return name if name.startswith("ekg-") else None


class StaggConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._host: str | None = None
        self._firmware: str | None = None

    async def _check(self, host: str) -> str | None:
        """Return an error key, or None if a supported kettle answers at host."""
        kettle = Kettle(host, session=async_get_clientsession(self.hass))
        try:
            self._firmware = (await kettle.check_firmware()).version
        except UnsupportedFirmwareError:
            return "unsupported_firmware"
        except (KettleError, ValueError) as err:
            LOGGER.debug("No kettle at %s: %s", host, err)
            return "cannot_connect"
        return None

    # ---- added by hand ------------------------------------------------------------------------

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            self._async_abort_entries_match({CONF_HOST: host})
            if not (error := await self._check(host)):
                # Without discovery there is no stable ID yet; discovery fills it in later (below).
                await self.async_set_unique_id(host)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=MODEL, data={CONF_HOST: host})
            errors["base"] = error
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(HOST_SCHEMA, user_input),
            errors=errors,
        )

    # ---- found on the network -------------------------------------------------------------------

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        unique_id = _unique_id_from_hostname(discovery_info.hostname)
        if unique_id is None:
            return self.async_abort(reason="not_supported")
        host = discovery_info.host
        # A kettle added by hand is keyed by its IP: give it the stable ID now.
        for entry in self._async_current_entries(include_ignore=False):
            if entry.unique_id == host or entry.data.get(CONF_HOST) == host:
                if entry.unique_id != unique_id:
                    self.hass.config_entries.async_update_entry(entry, unique_id=unique_id)
                return self.async_abort(reason="already_configured")
        await self.async_set_unique_id(unique_id)
        # Already set up: follow the kettle to its new IP address.
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})
        if await self._check(host):
            return self.async_abort(reason="cannot_connect")
        self._host = host
        self.context["title_placeholders"] = {"name": f"{MODEL} ({host})"}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._host is not None
        if user_input is not None:
            return self.async_create_entry(title=MODEL, data={CONF_HOST: self._host})
        self._set_confirm_only()
        return self.async_show_form(
            step_id="zeroconf_confirm",
            description_placeholders={"host": self._host, "firmware": self._firmware or "?"},
        )

    # ---- change the IP address ------------------------------------------------------------------

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            if not (error := await self._check(host)):
                return self.async_update_reload_and_abort(entry, data_updates={CONF_HOST: host})
            errors["base"] = error
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(HOST_SCHEMA, user_input or entry.data),
            errors=errors,
        )
