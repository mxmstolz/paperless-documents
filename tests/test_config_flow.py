"""Setting up, changing and sharing connections."""

from __future__ import annotations

from typing import Any

from aiohttp import ClientConnectionError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .conftest import API_KEY, DOMAIN, URL, mock_documents, setup_entry

INPUT = {"name": "Privat", "url": f" {URL}/ ", "api_key": API_KEY, "verify_ssl": True}


async def submit(hass: HomeAssistant, **change: Any) -> dict[str, Any]:
    """Fill in the setup form."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    return await hass.config_entries.flow.async_configure(
        flow["flow_id"], INPUT | change
    )


async def test_setup(hass: HomeAssistant, paperless: AiohttpClientMocker) -> None:
    """A connection is created once per server and API key."""
    result = await submit(hass)
    await hass.async_block_till_done()
    assert result["type"] == "create_entry"
    assert result["title"] == "Privat"
    assert result["data"] == {"url": URL, "api_key": API_KEY, "verify_ssl": True}

    assert (await submit(hass))["reason"] == "already_configured"
    assert (await submit(hass, api_key="other"))["type"] == "create_entry"


@pytest.mark.parametrize(
    ("answer", "errors"),
    [
        ({"status": 401}, {"api_key": "invalid_auth"}),
        ({"status": 403}, {"api_key": "forbidden"}),
        ({"status": 404}, {"url": "not_paperless"}),
        ({"text": "<html>", "json": None}, {"url": "not_paperless"}),
        ({"exc": ClientConnectionError()}, {"base": "cannot_connect"}),
    ],
)
async def test_setup_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    answer: dict[str, Any],
    errors: dict[str, str],
) -> None:
    """Each problem is shown at the field that causes it."""
    mock_documents(aioclient_mock, **answer)
    assert (await submit(hass))["errors"] == errors


@pytest.mark.parametrize(
    "url", ["paperless:8000", "192.168.1.20", "ftp://x", "http://"]
)
async def test_setup_invalid_url(hass: HomeAssistant, url: str) -> None:
    """Addresses without http are a common mistake."""
    assert (await submit(hass, url=url))["errors"] == {"url": "invalid_url"}


async def test_server_down_and_key_rejected(
    hass: HomeAssistant, entry: MockConfigEntry, aioclient_mock: AiohttpClientMocker
) -> None:
    """Home Assistant retries, and asks for a new API key if needed."""
    mock_documents(aioclient_mock, exc=ClientConnectionError())
    await setup_entry(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY

    aioclient_mock.clear_requests()
    mock_documents(aioclient_mock, status=401)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    (flow,) = hass.config_entries.flow.async_progress()

    aioclient_mock.clear_requests()
    mock_documents(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"api_key": "new"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data == {"url": URL, "api_key": "new", "verify_ssl": True}
    assert entry.state is ConfigEntryState.LOADED


async def test_reconfigure(
    hass: HomeAssistant, entry: MockConfigEntry, paperless: AiohttpClientMocker
) -> None:
    """The stored API key is not shown in the form."""
    await setup_entry(hass, entry)
    flow = await entry.start_reconfigure_flow(hass)
    assert API_KEY not in str(
        [field.description for field in flow["data_schema"].schema]
    )
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"url": URL, "api_key": "new", "verify_ssl": False}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {"url": URL, "api_key": "new", "verify_ssl": False}


async def test_share(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_admin_user: MockUser,
    hass_read_only_user: MockUser,
) -> None:
    """Only users who do not have access anyway can be selected; uploads are off."""
    await setup_entry(hass, entry)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    selector, _ = flow["data_schema"].schema.values()
    assert flow["data_schema"]({})["allow_upload"] is False
    offered = [option["value"] for option in selector.config["options"]]
    assert hass_read_only_user.id in offered
    assert hass_admin_user.id not in offered

    await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {"shared_users": [hass_read_only_user.id], "allow_upload": True},
    )
    await hass.async_block_till_done()
    assert entry.options == {
        "shared_users": [hass_read_only_user.id],
        "allow_upload": True,
    }
