"""Fixtures: a simulated kettle on a local port, and the integration set up against it."""

from __future__ import annotations

from collections.abc import AsyncIterator
from functools import partial
from unittest.mock import patch

import pytest
from aiohttp.test_utils import TestServer
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from stagg_ekg_pro import Kettle, WatchdogLimits
from stagg_ekg_pro.fake import FakeKettle

from custom_components.stagg_ekg_pro.const import DOMAIN

# The simulator heats 20x faster than real time.
FAST_LIMITS = WatchdogLimits(max_rise_c_per_s=1000, boil_window_s=0.5, boil_not_before_s=1.0)


class FastKettle(Kettle):
    """The real client, paced for tests and with the rate check loosened for the fast simulator."""

    def __init__(self, host: str, **kwargs) -> None:
        super().__init__(host, **{**kwargs, "min_interval": 0.02})

    async def heat(self, target_c=None, *, limits=None, on_update=None):
        return await super().heat(target_c, limits=limits or FAST_LIMITS, on_update=on_update)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
async def fake(socket_enabled) -> AsyncIterator[FakeKettle]:
    kettle = FakeKettle(time_scale=20, burst_limit=10_000)
    server = TestServer(kettle.app())
    await server.start_server()
    kettle.host = f"127.0.0.1:{server.port}"
    yield kettle
    await server.close()


@pytest.fixture
def fast_kettle():
    with (
        patch("custom_components.stagg_ekg_pro.Kettle", FastKettle),
        patch("custom_components.stagg_ekg_pro.config_flow.Kettle", partial(FastKettle)),
    ):
        yield


@pytest.fixture
async def setup_entry(hass: HomeAssistant, fake: FakeKettle, fast_kettle) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, title="Stagg EKG Pro", data={CONF_HOST: fake.host}, unique_id="ekg-fa-19-44"
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
