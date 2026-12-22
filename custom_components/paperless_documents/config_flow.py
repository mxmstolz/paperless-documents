"""Config flow for Paperless Documents (PROTOTYPE)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from yarl import URL

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import PaperlessAuthError, PaperlessClient, PaperlessError
from .const import DOMAIN


class PaperlessDocumentsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a connection to a Paperless server."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the server address and API key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                url = URL(user_input[CONF_URL].strip())
            except ValueError:
                url = URL()
            if url.scheme not in ("http", "https") or not url.host:
                errors[CONF_URL] = "invalid_url"
            else:
                client = PaperlessClient(
                    async_get_clientsession(self.hass, user_input[CONF_VERIFY_SSL]),
                    str(url),
                    user_input[CONF_API_KEY],
                )
                try:
                    await client.newest_documents(1)
                except PaperlessAuthError:
                    errors[CONF_API_KEY] = "invalid_auth"
                except PaperlessError:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=url.host, data={**user_input, CONF_URL: str(url)}
                    )

        schema = vol.Schema(
            {
                vol.Required(CONF_URL): str,
                vol.Required(CONF_API_KEY): str,
                vol.Required(CONF_VERIFY_SSL, default=True): bool,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )
