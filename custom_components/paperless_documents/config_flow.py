"""Config flow for Paperless Documents."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from yarl import URL

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_API_KEY, CONF_NAME, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .access import may_upload
from .api import (
    PaperlessAuthError,
    PaperlessClient,
    PaperlessConnectionError,
    PaperlessError,
    PaperlessForbiddenError,
)
from .const import CONF_ALLOW_UPLOAD, CONF_SHARED_USERS, DOMAIN, LOGGER

API_KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))

SERVER_FIELDS = {
    vol.Required(CONF_URL): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
    vol.Required(CONF_API_KEY): API_KEY_SELECTOR,
    vol.Required(CONF_VERIFY_SSL, default=True): bool,
}


class PaperlessDocumentsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a connection to a Paperless server."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ShareOptionsFlow:
        """Return the flow that shares a connection."""
        return ShareOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the server and its API key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = await self._async_validate(user_input)
            if not errors:
                self._async_abort_entries_match(
                    {CONF_URL: data[CONF_URL], CONF_API_KEY: data[CONF_API_KEY]}
                )
                return self.async_create_entry(title=user_input[CONF_NAME], data=data)

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {vol.Required(CONF_NAME, default="Paperless"): str} | SERVER_FIELDS
                ),
                user_input,
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the server or the API key."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = await self._async_validate(user_input)
            if not errors:
                return self.async_update_reload_and_abort(entry, data=data)

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(SERVER_FIELDS),
                user_input
                or {
                    CONF_URL: entry.data[CONF_URL],
                    CONF_VERIFY_SSL: entry.data[CONF_VERIFY_SSL],
                },
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start over after Paperless rejected the API key."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new API key."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = await self._async_validate({**entry.data, **user_input})
            if not errors:
                return self.async_update_reload_and_abort(entry, data=data)

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): API_KEY_SELECTOR}),
            description_placeholders={"name": entry.title},
            errors=errors,
        )

    async def _async_validate(
        self, user_input: Mapping[str, Any]
    ) -> tuple[dict[str, Any], dict[str, str]]:
        """Return the data to store and the errors by field."""
        data = {
            CONF_URL: user_input[CONF_URL].strip().rstrip("/"),
            CONF_API_KEY: user_input[CONF_API_KEY].strip(),
            CONF_VERIFY_SSL: user_input[CONF_VERIFY_SSL],
        }
        try:
            url = URL(data[CONF_URL])
        except ValueError:
            return data, {CONF_URL: "invalid_url"}
        if url.scheme not in ("http", "https") or not url.host:
            return data, {CONF_URL: "invalid_url"}

        client = PaperlessClient(
            async_get_clientsession(self.hass, data[CONF_VERIFY_SSL]),
            data[CONF_URL],
            data[CONF_API_KEY],
        )
        try:
            await client.check()
        except PaperlessAuthError:
            return data, {CONF_API_KEY: "invalid_auth"}
        except PaperlessForbiddenError:
            return data, {CONF_API_KEY: "forbidden"}
        except PaperlessConnectionError:
            return data, {"base": "cannot_connect"}
        except PaperlessError as err:
            LOGGER.debug("Not a Paperless server at %s: %s", data[CONF_URL], err)
            return data, {CONF_URL: "not_paperless"}
        return data, {}


class ShareOptionsFlow(OptionsFlowWithReload):
    """Choose who may read the documents, and if they may add some."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the users and the upload."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        users = {
            user.id: user.name or user.id
            for user in await self.hass.auth.async_get_users()
            if user.is_active and not user.system_generated and not user.is_admin
        }
        shared = [
            user_id
            for user_id in self.config_entry.options.get(CONF_SHARED_USERS, [])
            if user_id in users
        ]
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SHARED_USERS, default=shared): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=user_id, label=name)
                                for user_id, name in users.items()
                            ],
                            multiple=True,
                        )
                    ),
                    vol.Required(
                        CONF_ALLOW_UPLOAD, default=may_upload(self.config_entry)
                    ): bool,
                }
            ),
            description_placeholders={"name": self.config_entry.title},
        )
