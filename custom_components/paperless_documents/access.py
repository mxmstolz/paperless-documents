"""Decides who may read the documents of a connection."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.auth.models import User
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback

from .const import CONF_ALLOW_UPLOAD, CONF_SHARED_USERS, DOMAIN

if TYPE_CHECKING:
    from . import PaperlessConfigEntry


def may_read(user: User, entry: ConfigEntry) -> bool:
    """Return if the user is an administrator or the connection is shared with them."""
    return user.is_admin or user.id in entry.options.get(CONF_SHARED_USERS, ())


def may_upload(entry: ConfigEntry) -> bool:
    """Return if those who may read the connection may also add documents."""
    return entry.options.get(CONF_ALLOW_UPLOAD, False)


@callback
def async_readable_entry(
    hass: HomeAssistant, user: User, entry_id: str
) -> PaperlessConfigEntry | None:
    """Return a connection, or None if it does not exist for this user."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN or not may_read(user, entry):
        return None
    return entry


def is_loaded(entry: ConfigEntry) -> bool:
    """Return if the connection is set up and working."""
    return entry.state is ConfigEntryState.LOADED
