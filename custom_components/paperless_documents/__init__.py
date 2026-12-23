"""Paperless Documents: search and read Paperless-ngx documents in Home Assistant."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .api import PaperlessAuthError, PaperlessClient, PaperlessError
from .const import DOMAIN, STATIC_URL
from .http import DocumentFileView, DocumentUploadView
from .panel import async_update_panel
from .websocket import async_register_commands

type PaperlessConfigEntry = ConfigEntry[PaperlessClient]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register what all connections share."""
    integration = await async_get_integration(hass, DOMAIN)
    # The version in the path makes the apps load new files after an update.
    static_url = f"{STATIC_URL}/{integration.version}"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(static_url, str(Path(__file__).parent / "frontend"), True)]
    )
    hass.data[DOMAIN] = static_url
    hass.http.register_view(DocumentFileView)
    hass.http.register_view(DocumentUploadView)
    async_register_commands(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PaperlessConfigEntry) -> bool:
    """Set up a connection."""
    # Before the check, so that the panel can say what is wrong if it fails.
    await async_update_panel(hass)

    client = PaperlessClient(
        async_get_clientsession(hass, entry.data[CONF_VERIFY_SSL]),
        entry.data[CONF_URL],
        entry.data[CONF_API_KEY],
    )
    try:
        await client.check()
    except PaperlessAuthError as err:
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN, translation_key="invalid_auth"
        ) from err
    except PaperlessError as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"error": str(err)},
        ) from err
    entry.runtime_data = client
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PaperlessConfigEntry) -> bool:
    """Unload a connection."""
    await async_update_panel(hass)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: PaperlessConfigEntry) -> None:
    """Remove a connection."""
    await async_update_panel(hass)
