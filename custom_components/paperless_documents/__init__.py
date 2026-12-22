"""Paperless Documents: read Paperless-ngx documents in Home Assistant.

PROTOTYPE. It answers one question: can the Home Assistant apps for Android and
iPhone show and download a PDF that is passed through the Home Assistant server?
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .api import PaperlessClient, PaperlessError
from .const import DOMAIN, PANEL_ELEMENT, PANEL_URL_PATH, STATIC_URL
from .http import DocumentFileView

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
    websocket_api.async_register_command(hass, ws_newest_documents)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PaperlessConfigEntry) -> bool:
    """Set up a connection."""
    entry.runtime_data = PaperlessClient(
        async_get_clientsession(hass, entry.data[CONF_VERIFY_SSL]),
        entry.data[CONF_URL],
        entry.data[CONF_API_KEY],
    )
    if not frontend.async_panel_exists(hass, PANEL_URL_PATH):
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_URL_PATH,
            webcomponent_name=PANEL_ELEMENT,
            sidebar_title="Paperless",
            sidebar_icon="mdi:file-document-multiple",
            module_url=f"{hass.data[DOMAIN]}/panel.js",
            require_admin=True,
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PaperlessConfigEntry) -> bool:
    """Remove a connection, and the panel with the last one."""
    if not any(
        other.entry_id != entry.entry_id
        for other in hass.config_entries.async_loaded_entries(DOMAIN)
    ):
        frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    return True


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/newest"})
@websocket_api.async_response
async def ws_newest_documents(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the newest documents of the first connection."""
    entries: list[PaperlessConfigEntry] = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]
    if not entries:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "No connection")
        return
    try:
        documents = await entries[0].runtime_data.newest_documents()
    except PaperlessError as err:
        connection.send_error(msg["id"], "paperless_error", str(err))
        return
    connection.send_result(
        msg["id"], {"entry_id": entries[0].entry_id, "documents": documents}
    )
