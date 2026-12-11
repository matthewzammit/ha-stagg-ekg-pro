"""Constants for the Fellow Stagg EKG Pro integration."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Final

DOMAIN: Final = "stagg_ekg_pro"
LOGGER = logging.getLogger(__package__)

MANUFACTURER: Final = "Fellow"
MODEL: Final = "Stagg EKG Pro"

UPDATE_INTERVAL: Final = timedelta(seconds=5)
SETTINGS_EVERY: Final = 12
"""Read the settings record every this many status polls (about once a minute)."""

HEAT_START_TIMEOUT_S: Final = 45.0
"""How long turning the kettle on waits for heating to be confirmed."""

EVENT_HEAT_FINISHED: Final = f"{DOMAIN}_heat_finished"
"""Fired when a heat started by Home Assistant ends, however it ends."""

# How a heat started from Home Assistant ended (sensor "last heat").
HEAT_NONE: Final = "none"
HEAT_HEATING: Final = "heating"
HEAT_REACHED: Final = "reached"
HEAT_SWITCHED_OFF: Final = "switched_off"
HEAT_STOPPED: Final = "stopped"
HEAT_SAFETY_STOP: Final = "safety_stop"
HEAT_REFUSED: Final = "refused"
HEAT_LOST_CONTACT: Final = "lost_contact"
HEAT_ERROR: Final = "error"
HEAT_OUTCOMES: Final = [
    HEAT_NONE,
    HEAT_HEATING,
    HEAT_REACHED,
    HEAT_SWITCHED_OFF,
    HEAT_STOPPED,
    HEAT_SAFETY_STOP,
    HEAT_REFUSED,
    HEAT_LOST_CONTACT,
    HEAT_ERROR,
]

CARD_URL_BASE: Final = f"/{DOMAIN}_static"
CARD_FILE: Final = "stagg-ekg-pro-cards.js"
