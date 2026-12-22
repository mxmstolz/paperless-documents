"""Minimal read-only Paperless-ngx client (PROTOTYPE)."""

from __future__ import annotations

from typing import Any

from aiohttp import ClientError, ClientResponse, ClientSession, ClientTimeout

# Supported by Paperless-ngx 2.19 up to the current release.
ACCEPT = "application/json; version=9"
JSON_TIMEOUT = ClientTimeout(total=30)
# A large file may take long as a whole, but must keep flowing.
FILE_TIMEOUT = ClientTimeout(total=None, connect=10, sock_read=60)


class PaperlessError(Exception):
    """Paperless cannot be reached or gave an unusable answer."""


class PaperlessAuthError(PaperlessError):
    """Paperless rejected the API key."""


class PaperlessClient:
    """Talks to one Paperless server as one Paperless user."""

    def __init__(self, session: ClientSession, url: str, api_key: str) -> None:
        """Initialize the client."""
        self._session = session
        self._url = url.rstrip("/")
        self._auth = {"Authorization": f"Token {api_key}"}

    async def newest_documents(self, count: int = 10) -> list[dict[str, Any]]:
        """Return the most recently added documents."""
        params = {
            "ordering": "-added",
            "page_size": str(count),
            "fields": "id,title,created",
        }
        try:
            async with self._session.get(
                f"{self._url}/api/documents/",
                params=params,
                headers={**self._auth, "Accept": ACCEPT},
                timeout=JSON_TIMEOUT,
            ) as response:
                _raise_for_status(response)
                results = (await response.json())["results"]
                return [
                    {key: doc[key] for key in ("id", "title", "created")}
                    for doc in results
                ]
        except (ClientError, TimeoutError, ValueError, KeyError, TypeError) as err:
            raise PaperlessError(str(err)) from err

    async def open_file(self, document_id: int, kind: str) -> ClientResponse:
        """Open a document file. The caller must release the response."""
        try:
            response = await self._session.get(
                f"{self._url}/api/documents/{document_id}/{kind}/",
                headers=self._auth,
                timeout=FILE_TIMEOUT,
            )
        except (ClientError, TimeoutError) as err:
            raise PaperlessError(str(err)) from err
        try:
            _raise_for_status(response)
        except PaperlessError:
            response.release()
            raise
        return response


def _raise_for_status(response: ClientResponse) -> None:
    if response.status in (401, 403):
        raise PaperlessAuthError(f"HTTP {response.status}")
    if response.status != 200:
        raise PaperlessError(f"HTTP {response.status}")
