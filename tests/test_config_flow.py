"""Adding the kettle by IP address, finding it on the network, and changing its address."""

from __future__ import annotations

from ipaddress import ip_address

from homeassistant.config_entries import SOURCE_USER, SOURCE_ZEROCONF
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.stagg_ekg_pro.const import DOMAIN


def zeroconf_info(host: str, hostname: str = "EKG-fa-19-44.local.") -> ZeroconfServiceInfo:
    address = ip_address(host.split(":")[0])
    return ZeroconfServiceInfo(
        ip_address=address,
        ip_addresses=[address],
        hostname=hostname,
        name="EKG._ekg._tcp.local.",
        port=8888,
        type="_ekg._tcp.local.",
        properties={},
    )


async def test_user_flow(hass: HomeAssistant, fake, fast_kettle) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: fake.host})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_HOST: fake.host}


async def test_user_flow_cannot_connect(hass: HomeAssistant, fast_kettle, socket_enabled) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: "127.0.0.1:9"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_old_firmware(hass: HomeAssistant, fake, fast_kettle) -> None:
    fake.firmware = "1.1.75"
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: fake.host})
    assert result["errors"] == {"base": "unsupported_firmware"}


async def test_zeroconf_discovery(hass: HomeAssistant, fake, fast_kettle) -> None:
    # The simulator listens on a random port, so discovery's IP alone can't reach it: patch the host.
    info = zeroconf_info("127.0.0.1")
    object.__setattr__(info, "ip_address", ip_address("127.0.0.1"))
    from unittest.mock import patch

    with patch.object(ZeroconfServiceInfo, "host", new=property(lambda self: fake.host)):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_ZEROCONF}, data=info
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "zeroconf_confirm"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "ekg-fa-19-44"


async def test_zeroconf_follows_a_new_ip(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_HOST: "192.168.1.10"}, unique_id="ekg-fa-19-44")
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=zeroconf_info("192.168.1.22")
    )
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == "192.168.1.22"


async def test_zeroconf_gives_a_manual_entry_its_stable_id(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_HOST: "192.168.1.10"}, unique_id="192.168.1.10")
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=zeroconf_info("192.168.1.10")
    )
    assert result["reason"] == "already_configured"
    assert entry.unique_id == "ekg-fa-19-44"


async def test_zeroconf_ignores_other_devices(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=zeroconf_info("192.168.1.30", "printer.local.")
    )
    assert result["reason"] == "not_supported"


async def test_reconfigure(hass: HomeAssistant, setup_entry, fake) -> None:
    result = await setup_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: fake.host})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful"
