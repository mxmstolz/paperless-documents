"""Shared fixtures."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

# Imported here, before the test kit puts its own custom_components first.
from custom_components.paperless_documents.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

URL = "http://paperless.test:8000"
API_KEY = "secret-key"

RAW_DOCUMENT = {
    "id": 7,
    "title": "Rechnung",
    "created": "2026-03-01",
    "added": "2026-03-02T10:00:00Z",
    "correspondent": 3,
    "document_type": 4,
    "tags": [1, 2],
    "mime_type": "application/pdf",
    "archived_file_name": None,
}


@pytest.fixture(autouse=True)
def custom_integrations(enable_custom_integrations: None) -> Generator[None]:
    """Let Home Assistant find the integration."""
    yield


@pytest.fixture
def entry() -> MockConfigEntry:
    """Return a connection."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Paperless",
        data={"url": URL, "api_key": API_KEY, "verify_ssl": True},
    )


@pytest.fixture
def paperless(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """Answer like a current Paperless server with one document."""
    mock_documents(aioclient_mock)
    return aioclient_mock


def mock_documents(
    mock: AiohttpClientMocker, api_version: str = "10", **kwargs: object
) -> None:
    """Answer requests for the list of documents."""
    mock.get(
        f"{URL}/api/documents/",
        **(
            {
                "json": {"count": 1, "next": None, "results": [RAW_DOCUMENT]},
                "headers": {"X-Api-Version": api_version},
            }
            | kwargs
        ),
    )


async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set up the integration with a connection."""
    assert await async_setup_component(hass, "http", {})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
