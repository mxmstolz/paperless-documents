"""Passes document files from Paperless through to the browser (PROTOTYPE)."""

from __future__ import annotations

from http import HTTPStatus

from aiohttp import ClientError, hdrs, web

from homeassistant.components.http import KEY_HASS, KEY_HASS_USER, HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import Unauthorized

from .api import PaperlessError
from .const import DOMAIN

KINDS = ("preview", "thumb", "download")

# Shown directly on Home Assistant's own origin, so nothing that can run scripts.
INLINE_TYPES = frozenset(
    {
        "application/pdf",
        "image/gif",
        "image/jpeg",
        "image/png",
        "image/webp",
        "text/plain",
    }
)


class DocumentFileView(HomeAssistantView):
    """Serve the files of a document without exposing the API key."""

    url = f"/api/{DOMAIN}/{{entry_id}}/{{document_id:\\d+}}/{{kind}}"
    name = f"api:{DOMAIN}:file"

    async def get(
        self, request: web.Request, entry_id: str, document_id: str, kind: str
    ) -> web.StreamResponse:
        """Stream one file."""
        if not request[KEY_HASS_USER].is_admin:
            raise Unauthorized
        entry = request.app[KEY_HASS].config_entries.async_get_entry(entry_id)
        if (
            kind not in KINDS
            or entry is None
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
        ):
            return web.Response(status=HTTPStatus.NOT_FOUND)

        try:
            upstream = await entry.runtime_data.open_file(int(document_id), kind)
        except PaperlessError as err:
            return web.Response(status=HTTPStatus.BAD_GATEWAY, text=str(err))

        async with upstream:
            attachment = kind == "download" or upstream.content_type not in INLINE_TYPES
            headers = {
                hdrs.CACHE_CONTROL: "private, no-store",
                hdrs.X_CONTENT_TYPE_OPTIONS: "nosniff",
                hdrs.CONTENT_TYPE: upstream.content_type,
            }
            # Paperless names the file, including the variant for umlauts.
            if disposition := upstream.headers.get(hdrs.CONTENT_DISPOSITION):
                _, _, parameters = disposition.partition(";")
                headers[hdrs.CONTENT_DISPOSITION] = (
                    f"{'attachment' if attachment else 'inline'};{parameters}"
                )
            elif attachment:
                headers[hdrs.CONTENT_DISPOSITION] = "attachment"
            if upstream.content_length is not None and (
                hdrs.CONTENT_ENCODING not in upstream.headers
            ):
                headers[hdrs.CONTENT_LENGTH] = str(upstream.content_length)

            response = web.StreamResponse(headers=headers)
            await response.prepare(request)
            try:
                async for chunk in upstream.content.iter_chunked(64 * 1024):
                    await response.write(chunk)
            except (ClientError, TimeoutError):
                # Too late for an error status: break off so that the browser
                # does not take the partial file for a complete one.
                if request.transport is not None:
                    request.transport.abort()
                raise
            await response.write_eof()
            return response
