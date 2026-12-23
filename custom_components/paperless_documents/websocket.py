"""WebSocket commands for the Paperless panel."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from datetime import timedelta
from functools import wraps
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv

from .access import async_readable_entry, is_loaded, may_read, may_upload
from .api import (
    DocumentQuery,
    PaperlessAuthError,
    PaperlessClient,
    PaperlessConnectionError,
    PaperlessError,
    PaperlessNotFoundError,
)
from .const import DOMAIN

THUMBNAIL_EXPIRATION = timedelta(hours=1)

type Handler = Callable[
    [HomeAssistant, PaperlessClient, dict[str, Any]], Awaitable[Any]
]


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_connections)
    websocket_api.async_register_command(hass, ws_labels)
    websocket_api.async_register_command(hass, ws_search)
    websocket_api.async_register_command(hass, ws_document)
    websocket_api.async_register_command(hass, ws_upload_status)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/connections"})
@callback
def ws_connections(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the connections the user may read."""
    connection.send_result(
        msg["id"],
        [
            {
                "entry_id": entry.entry_id,
                "title": entry.title,
                "available": is_loaded(entry),
                "can_upload": may_upload(entry),
            }
            for entry in hass.config_entries.async_entries(
                DOMAIN, include_ignore=False, include_disabled=False
            )
            if may_read(connection.user, entry)
        ],
    )


def _with_client(
    handler: Handler,
) -> Callable[
    [HomeAssistant, websocket_api.ActiveConnection, dict[str, Any]],
    Coroutine[Any, Any, None],
]:
    """Check access, hand over the client and translate its errors."""

    @wraps(handler)
    async def wrapper(
        hass: HomeAssistant,
        connection: websocket_api.ActiveConnection,
        msg: dict[str, Any],
    ) -> None:
        entry = async_readable_entry(hass, connection.user, msg["entry_id"])
        if entry is None:
            connection.send_error(
                msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown connection"
            )
            return
        if not is_loaded(entry):
            connection.send_error(
                msg["id"], "cannot_connect", "Connection is not available"
            )
            return
        try:
            result = await handler(hass, entry.runtime_data, msg)
        except PaperlessAuthError as err:
            entry.async_start_reauth(hass)
            connection.send_error(msg["id"], "invalid_auth", str(err))
        except PaperlessConnectionError as err:
            connection.send_error(msg["id"], "cannot_connect", str(err))
        except PaperlessNotFoundError as err:
            connection.send_error(msg["id"], "document_not_found", str(err))
        except PaperlessError as err:
            connection.send_error(msg["id"], "paperless_error", str(err))
        else:
            connection.send_result(msg["id"], result)

    return wrapper


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/labels", vol.Required("entry_id"): str}
)
@websocket_api.async_response
@_with_client
async def ws_labels(
    hass: HomeAssistant, client: PaperlessClient, msg: dict[str, Any]
) -> dict[str, Any]:
    """Return everything a document can be filed under."""
    kinds = ("tags", "correspondents", "document_types", "storage_paths")
    return dict(
        zip(
            kinds,
            await asyncio.gather(*(client.labels(kind) for kind in kinds)),
            strict=True,
        )
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/search",
        vol.Required("entry_id"): str,
        vol.Optional("text", default=""): vol.All(str, vol.Length(max=500)),
        vol.Optional("tags", default=list): [cv.positive_int],
        vol.Optional("correspondent"): cv.positive_int,
        vol.Optional("document_type"): cv.positive_int,
        vol.Optional("storage_path"): cv.positive_int,
        vol.Optional("created_from"): cv.date,
        vol.Optional("created_to"): cv.date,
        vol.Optional("inbox", default=False): bool,
        vol.Optional("page", default=1): vol.All(int, vol.Range(min=1)),
    }
)
@websocket_api.async_response
@_with_client
async def ws_search(
    hass: HomeAssistant, client: PaperlessClient, msg: dict[str, Any]
) -> dict[str, Any]:
    """Return one page of matching documents."""
    result = await client.search(
        DocumentQuery(
            text=msg["text"],
            tags=tuple(msg["tags"]),
            correspondent=msg.get("correspondent"),
            document_type=msg.get("document_type"),
            storage_path=msg.get("storage_path"),
            created_from=msg.get("created_from"),
            created_to=msg.get("created_to"),
            inbox=msg["inbox"],
            page=msg["page"],
        )
    )
    # Signed here, or the panel would need another request for every thumbnail.
    for document in result["documents"]:
        document["thumbnail"] = async_sign_path(
            hass,
            f"/api/{DOMAIN}/{msg['entry_id']}/{document['id']}/thumb",
            THUMBNAIL_EXPIRATION,
        )
    return result


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/document",
        vol.Required("entry_id"): str,
        vol.Required("document_id"): cv.positive_int,
    }
)
@websocket_api.async_response
@_with_client
async def ws_document(
    hass: HomeAssistant, client: PaperlessClient, msg: dict[str, Any]
) -> dict[str, Any]:
    """Return a single document."""
    return await client.document(msg["document_id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/upload_status",
        vol.Required("entry_id"): str,
        vol.Required("task_id"): str,
    }
)
@websocket_api.async_response
@_with_client
async def ws_upload_status(
    hass: HomeAssistant, client: PaperlessClient, msg: dict[str, Any]
) -> dict[str, Any]:
    """Return what became of an uploaded file."""
    return {"status": await client.upload_status(msg["task_id"])}
