"""Polls the kettle and runs watched heats for the Fellow Stagg EKG Pro integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from stagg_ekg_pro import (
    FirmwareInfo,
    Kettle,
    KettleError,
    LostContactError,
    SafetyError,
    SafetyStop,
    Settings,
    Status,
)

from .const import (
    DOMAIN,
    EVENT_HEAT_FINISHED,
    HEAT_ERROR,
    HEAT_HEATING,
    HEAT_LOST_CONTACT,
    HEAT_NONE,
    HEAT_REACHED,
    HEAT_REFUSED,
    HEAT_SAFETY_STOP,
    HEAT_START_TIMEOUT_S,
    HEAT_STOPPED,
    HEAT_SWITCHED_OFF,
    LOGGER,
    SETTINGS_EVERY,
    UPDATE_INTERVAL,
)

type StaggConfigEntry = ConfigEntry[StaggCoordinator]


@dataclass
class HeatOutcome:
    """How the last heat started from Home Assistant went."""

    state: str = HEAT_NONE
    message: str | None = None
    target_c: float | None = None
    reason: str | None = None
    water_estimate_l: float | None = None


@dataclass
class KettleData:
    """Everything the entities show."""

    status: Status
    settings: Settings | None
    water: str
    water_estimate_l: float | None
    heat: HeatOutcome = field(default_factory=HeatOutcome)


class StaggCoordinator(DataUpdateCoordinator[KettleData]):
    """One per kettle. Every request goes through the same Kettle, so they are paced together."""

    config_entry: StaggConfigEntry

    def __init__(self, hass: HomeAssistant, entry: StaggConfigEntry, kettle: Kettle) -> None:
        super().__init__(
            hass, LOGGER, config_entry=entry, name=f"{DOMAIN} {kettle.host}", update_interval=UPDATE_INTERVAL
        )
        self.kettle = kettle
        self.firmware: FirmwareInfo | None = None
        self._settings: Settings | None = None
        self._polls_since_settings = 0
        self._heat_task: asyncio.Task[None] | None = None
        self._heat = HeatOutcome()

    @property
    def heating_watched(self) -> bool:
        return self._heat_task is not None and not self._heat_task.done()

    async def _async_setup(self) -> None:
        try:
            self.firmware = await self.kettle.check_firmware()
        except KettleError as err:
            raise UpdateFailed(f"Can't reach the kettle: {err}") from err

    async def _async_update_data(self) -> KettleData:
        # A watched heat reads the status every second and pushes it here; don't add more requests.
        if self.heating_watched and self.data is not None:
            return self._build(self.data.status)
        try:
            status = await self.kettle.status()
            if self._settings is None or self._polls_since_settings >= SETTINGS_EVERY:
                self._settings = await self.kettle.settings()
                self._polls_since_settings = 0
            else:
                self._polls_since_settings += 1
        except KettleError as err:
            raise UpdateFailed(str(err)) from err
        return self._build(status)

    def _build(self, status: Status) -> KettleData:
        return KettleData(
            status=status,
            settings=self._settings,
            water=self.kettle.water.state.value,
            water_estimate_l=self.kettle.water.estimate_l,
            heat=HeatOutcome(**vars(self._heat)),
        )

    def _push(self, status: Status | None = None) -> None:
        if status is None and self.data is None:
            return
        self.async_set_updated_data(self._build(status or self.data.status))

    def settings_changed(self, settings: Settings) -> None:
        """A setting was written and read back."""
        self._settings = settings
        self._polls_since_settings = 0
        self._push()

    # ---- heating ---------------------------------------------------------------------------------

    async def async_start_heat(self, target_c: float | None = None) -> None:
        """Start a heat watched by the library's safety watchdog; return once heating is confirmed."""
        if self.heating_watched:
            return
        started = asyncio.Event()
        self._heat = HeatOutcome(state=HEAT_HEATING, target_c=target_c)
        self._heat_task = self.config_entry.async_create_background_task(
            self.hass, self._run_heat(target_c, started), f"{DOMAIN} heat"
        )
        waiter = asyncio.ensure_future(started.wait())
        await asyncio.wait(
            {self._heat_task, waiter}, timeout=HEAT_START_TIMEOUT_S, return_when=asyncio.FIRST_COMPLETED
        )
        waiter.cancel()
        if self._heat_task.done() and self._heat.state in (HEAT_REFUSED, HEAT_ERROR, HEAT_LOST_CONTACT):
            if self._heat.state == HEAT_REFUSED:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="heat_refused",
                    translation_placeholders={"reason": self._heat.message or ""},
                )
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="heat_failed",
                translation_placeholders={"reason": self._heat.message or ""},
            )

    async def _run_heat(self, target_c: float | None, started: asyncio.Event) -> None:
        def on_update(status: Status) -> None:
            started.set()
            self._push(status)

        try:
            result = await self.kettle.heat(target_c, on_update=on_update)
        except asyncio.CancelledError:
            if self._heat.state == HEAT_HEATING:
                self._finish(HEAT_STOPPED, "Stopped watching from Home Assistant.")
            raise
        except SafetyStop as stop:
            self._finish(HEAT_SAFETY_STOP, f"{stop} The kettle was switched off.", reason=stop.reason)
        except SafetyError as err:
            self._finish(HEAT_REFUSED, str(err))
        except LostContactError as err:
            self._finish(HEAT_LOST_CONTACT, str(err))
        except KettleError as err:
            self._finish(HEAT_ERROR, str(err))
        else:
            temp = result.status.temperature_c
            if result.boiled:
                self._finish(
                    HEAT_REACHED,
                    f"Boiled at {temp:.1f} °C after {result.seconds:.0f} s and switched off.",
                    water=result.water_estimate_l,
                )
            elif result.reached:
                self._finish(
                    HEAT_REACHED,
                    f"Reached {temp:.1f} °C in {result.seconds:.0f} s.",
                    water=result.water_estimate_l,
                )
            else:
                self._finish(HEAT_SWITCHED_OFF, f"Switched off at {temp:.1f} °C, before reaching the target.")
        await self.async_request_refresh()

    def _finish(
        self, state: str, message: str, *, reason: str | None = None, water: float | None = None
    ) -> None:
        self._heat = HeatOutcome(
            state=state, message=message, target_c=self._heat.target_c, reason=reason, water_estimate_l=water
        )
        log = LOGGER.warning if state in (HEAT_SAFETY_STOP, HEAT_LOST_CONTACT, HEAT_ERROR) else LOGGER.info
        log("Kettle heat %s: %s", state, message)
        self.hass.bus.async_fire(
            EVENT_HEAT_FINISHED,
            {"entry_id": self.config_entry.entry_id, "outcome": state, "message": message, "reason": reason},
        )
        self._push()

    async def async_stop(self) -> None:
        """Switch the kettle off, whether or not Home Assistant started the heat."""
        if self.heating_watched:
            assert self._heat_task is not None
            self._finish(HEAT_STOPPED, "Switched off from Home Assistant.")
            self._heat_task.cancel()
        try:
            status = await self.kettle.stop_heating()
        except KettleError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"reason": str(err)},
            ) from err
        self._push(status)

    async def async_shutdown(self) -> None:
        # Stop watching; the kettle carries on as if its button had been pressed.
        if self.heating_watched:
            assert self._heat_task is not None
            self._heat_task.cancel()
        await super().async_shutdown()
