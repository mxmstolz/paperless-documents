"""Passes document files through between Paperless and the browser."""

from __future__ import annotations

from http import HTTPStatus
from urllib.parse import unquote

from aiohttp import ClientError, hdrs, web

from homeassistant.components.http import KEY_HASS, KEY_HASS_USER, HomeAssistantView

from .access import async_readable_entry, is_loaded, may_upload
from .api import (
    PaperlessAuthError,
    PaperlessConnectionError,
    PaperlessError,
    PaperlessForbiddenError,
    PaperlessNotFoundError,
    PaperlessRejectedError,
)
from .const import DOMAIN, LOGGER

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
        hass = request.app[KEY_HASS]
        entry = async_readable_entry(hass, request[KEY_HASS_USER], entry_id)
        if kind not in KINDS or entry is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        if not is_loaded(entry):
            return web.Response(status=HTTPStatus.SERVICE_UNAVAILABLE)

        try:
            upstream = await entry.runtime_data.open_file(int(document_id), kind)
        except PaperlessNotFoundError:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        except PaperlessAuthError:
            entry.async_start_reauth(hass)
            return web.Response(status=HTTPStatus.BAD_GATEWAY)
        except PaperlessError as err:
            LOGGER.debug("Could not open document %s: %s", document_id, err)
            return web.Response(status=HTTPStatus.BAD_GATEWAY)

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
            if hdrs.CONTENT_ENCODING not in upstream.headers and (
                length := upstream.headers.get(hdrs.CONTENT_LENGTH)
            ):
                headers[hdrs.CONTENT_LENGTH] = length

            response = web.StreamResponse(headers=headers)
            await response.prepare(request)
            try:
                async for chunk in upstream.content.iter_chunked(64 * 1024):
                    await response.write(chunk)
            except (ClientError, TimeoutError) as err:
                # Too late for an error status: break off so that the browser
                # does not take the partial file for a complete one.
                LOGGER.debug("Document %s broke off: %s", document_id, err)
                if request.transport is not None:
                    request.transport.abort()
                return response
            await response.write_eof()
            return response


class DocumentUploadView(HomeAssistantView):
    """Take a file and hand it over to Paperless."""

    url = f"/api/{DOMAIN}/{{entry_id}}/upload"
    name = f"api:{DOMAIN}:upload"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        """Stream one file; the request consists of nothing else.

        Unlike a form, it can be passed on without storing it or limiting its size.
        """
        hass = request.app[KEY_HASS]
        entry = async_readable_entry(hass, request[KEY_HASS_USER], entry_id)
        if entry is None:
            return self._error(HTTPStatus.NOT_FOUND, "not_found")
        if not may_upload(entry):
            return self._error(HTTPStatus.FORBIDDEN, "upload_forbidden")
        if not is_loaded(entry):
            return self._error(HTTPStatus.SERVICE_UNAVAILABLE, "cannot_connect")
        # A header, because addresses end up in the logs of proxies.
        name = unquote(request.headers.get("X-File-Name", ""))
        if not name:
            return self._error(HTTPStatus.BAD_REQUEST, "upload_rejected")
        if request.content_length is None:
            return self._error(HTTPStatus.LENGTH_REQUIRED, "upload_rejected")

        try:
            task_id = await entry.runtime_data.upload(
                name,
                request.content_length,
                request.content.iter_chunked(64 * 1024),
            )
        except PaperlessAuthError:
            entry.async_start_reauth(hass)
            return self._error(HTTPStatus.BAD_GATEWAY, "invalid_auth")
        except PaperlessForbiddenError:
            return self._error(HTTPStatus.FORBIDDEN, "upload_forbidden")
        except PaperlessRejectedError:
            return self._error(HTTPStatus.BAD_REQUEST, "upload_rejected")
        except PaperlessConnectionError as err:
            LOGGER.debug("Upload broke off: %s", err)
            return self._error(HTTPStatus.BAD_GATEWAY, "cannot_connect")
        except PaperlessError as err:
            LOGGER.warning("Paperless did not take an upload: %s", err)
            return self._error(HTTPStatus.BAD_GATEWAY, "paperless_error")
        return self.json({"task_id": task_id})

    def _error(self, status: HTTPStatus, code: str) -> web.Response:
        return self.json({"code": code}, status)
