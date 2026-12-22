"""Keeps the Paperless panel in the sidebar in line with the connections."""

from __future__ import annotations

from homeassistant.components import frontend, panel_custom
from homeassistant.core import HomeAssistant

from .const import CONF_SHARED_USERS, DOMAIN, PANEL_ELEMENT, PANEL_URL_PATH


async def async_update_panel(hass: HomeAssistant) -> None:
    """Show the panel while there are connections.

    Home Assistant can offer a panel to administrators or to everybody. It is
    offered to everybody once a connection is shared; what a user gets to see in it
    is decided on every request.
    """
    entries = hass.config_entries.async_entries(
        DOMAIN, include_ignore=False, include_disabled=False
    )
    panel = hass.data.get(frontend.DATA_PANELS, {}).get(PANEL_URL_PATH)
    if not entries:
        if panel is not None:
            frontend.async_remove_panel(hass, PANEL_URL_PATH)
        return

    require_admin = not any(entry.options.get(CONF_SHARED_USERS) for entry in entries)
    if panel is not None:
        if panel.require_admin == require_admin:
            return
        frontend.async_remove_panel(hass, PANEL_URL_PATH)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_ELEMENT,
        sidebar_title="Paperless",
        sidebar_icon="mdi:file-document-multiple",
        module_url=f"{hass.data[DOMAIN]}/panel.js",
        require_admin=require_admin,
    )
