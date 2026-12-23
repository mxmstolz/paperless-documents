"""Client for Paperless-ngx. It reads and adds documents, but never changes any."""

from __future__ import annotations

from collections.abc import AsyncIterable, AsyncIterator, Mapping
from dataclasses import dataclass
from datetime import date
import re
from typing import Any
from uuid import uuid4

from aiohttp import ClientError, ClientResponse, ClientSession, ClientTimeout

# Version 9 is served by Paperless-ngx 2.19 up to the current release.
ACCEPT = "application/json; version=9"
# From this API version on, Paperless has a search index for parts of words.
API_VERSION_TEXT_SEARCH = 10

JSON_TIMEOUT = ClientTimeout(total=30)
# A large file may take long as a whole, but must keep flowing.
FILE_TIMEOUT = ClientTimeout(total=None, connect=10, sock_read=60)

PAGE_SIZE = 25
LABEL_PAGE_SIZE = 1000

DOCUMENT_FIELDS = (
    "id",
    "title",
    "created",
    "added",
    "correspondent",
    "document_type",
    "tags",
    "mime_type",
    "archived_file_name",
)


class PaperlessError(Exception):
    """Paperless gave an unusable answer."""


class PaperlessConnectionError(PaperlessError):
    """Paperless cannot be reached."""


class PaperlessAuthError(PaperlessError):
    """Paperless rejected the API key."""


class PaperlessForbiddenError(PaperlessError):
    """The Paperless user may not see this."""


class PaperlessNotFoundError(PaperlessError):
    """The document does not exist or is hidden from the Paperless user."""


class PaperlessRejectedError(PaperlessError):
    """Paperless does not take this file."""


@dataclass(frozen=True, kw_only=True)
class DocumentQuery:
    """What to look for. Everything that is set must match."""

    text: str = ""
    tags: tuple[int, ...] = ()
    correspondent: int | None = None
    document_type: int | None = None
    storage_path: int | None = None
    created_from: date | None = None
    created_to: date | None = None
    inbox: bool = False
    page: int = 1


class PaperlessClient:
    """Talks to one Paperless server as one Paperless user."""

    def __init__(self, session: ClientSession, url: str, api_key: str) -> None:
        """Initialize the client."""
        self._session = session
        self._url = url.rstrip("/")
        self._auth = {"Authorization": f"Token {api_key}"}
        self._api_version: int | None = None

    async def check(self) -> None:
        """Raise if the server or the API key does not work."""
        await self._get_json("documents/", {"page_size": "1", "fields": "id"})

    async def search(self, query: DocumentQuery) -> dict[str, Any]:
        """Return one page of matching documents."""
        params = {
            "page": str(query.page),
            "page_size": str(PAGE_SIZE),
            "fields": ",".join(DOCUMENT_FIELDS),
        }
        if text := query.text.strip():
            if self._api_version is None:
                await self.check()
            params |= _text_params(text, self._api_version or 0)
        else:
            params["ordering"] = "-added"
        if query.tags:
            params["tags__id__all"] = ",".join(map(str, query.tags))
        if query.correspondent is not None:
            params["correspondent__id"] = str(query.correspondent)
        if query.document_type is not None:
            params["document_type__id"] = str(query.document_type)
        if query.storage_path is not None:
            params["storage_path__id"] = str(query.storage_path)
        if query.created_from is not None:
            params["created__date__gte"] = query.created_from.isoformat()
        if query.created_to is not None:
            params["created__date__lte"] = query.created_to.isoformat()
        if query.inbox:
            params["is_in_inbox"] = "true"

        data = await self._get_json("documents/", params)
        try:
            return {
                "count": data["count"],
                "has_more": data["next"] is not None,
                "documents": [_document(raw) for raw in data["results"]],
            }
        except (KeyError, TypeError) as err:
            raise PaperlessError("Unexpected answer from Paperless") from err

    async def document(self, document_id: int) -> dict[str, Any]:
        """Return a single document."""
        data = await self._get_json(
            f"documents/{document_id}/", {"fields": ",".join(DOCUMENT_FIELDS)}
        )
        try:
            return _document(data)
        except (KeyError, TypeError) as err:
            raise PaperlessError("Unexpected answer from Paperless") from err

    async def labels(self, kind: str) -> list[dict[str, Any]]:
        """Return all tags, correspondents, document types or storage paths.

        A Paperless user without the permission to list them can still search,
        so this is no error.
        """
        labels: list[dict[str, Any]] = []
        page = 1
        while True:
            try:
                data = await self._get_json(
                    f"{kind}/",
                    {
                        "page": str(page),
                        "page_size": str(LABEL_PAGE_SIZE),
                        "ordering": "name",
                    },
                )
            except PaperlessForbiddenError:
                return []
            try:
                labels.extend(
                    {
                        "id": raw["id"],
                        "name": raw["name"],
                        "color": raw.get("color"),
                        "text_color": raw.get("text_color"),
                    }
                    for raw in data["results"]
                )
                if data["next"] is None:
                    return labels
            except (AttributeError, KeyError, TypeError) as err:
                raise PaperlessError("Unexpected answer from Paperless") from err
            page += 1

    async def open_file(self, document_id: int, kind: str) -> ClientResponse:
        """Open a document file. The caller must release the response."""
        try:
            response = await self._session.get(
                f"{self._url}/api/documents/{document_id}/{kind}/",
                headers=self._auth,
                timeout=FILE_TIMEOUT,
            )
        except (ClientError, TimeoutError) as err:
            raise PaperlessConnectionError(str(err)) from err
        try:
            _raise_for_status(response)
        except PaperlessError:
            response.release()
            raise
        return response

    async def upload(self, name: str, size: int, content: AsyncIterable[bytes]) -> str:
        """Hand over a file and return the id of the task that turns it into a document."""
        boundary = uuid4().hex
        name = re.sub(r"[\r\n]", " ", name).replace("\\", "\\\\").replace('"', '\\"')
        head = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="document"; filename="{name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode()
        tail = f"\r\n--{boundary}--\r\n".encode()

        async def body() -> AsyncIterator[bytes]:
            yield head
            async for chunk in content:
                yield chunk
            yield tail

        try:
            async with self._session.post(
                f"{self._url}/api/documents/post_document/",
                data=body(),
                headers={
                    **self._auth,
                    "Accept": ACCEPT,
                    "Content-Type": f"multipart/form-data; boundary={boundary}",
                    # Paperless takes a form of unknown length for an empty one.
                    "Content-Length": str(len(head) + size + len(tail)),
                },
                timeout=FILE_TIMEOUT,
                # A redirect would turn this into a request without the file.
                allow_redirects=False,
            ) as response:
                if response.status in (400, 413, 415):
                    raise PaperlessRejectedError(f"HTTP {response.status}")
                _raise_for_status(response)
                task_id = await response.json()
        except (ClientError, TimeoutError) as err:
            raise PaperlessConnectionError(str(err)) from err
        except ValueError as err:
            raise PaperlessError("Unexpected answer from Paperless") from err
        if not isinstance(task_id, str):
            raise PaperlessError("Unexpected answer from Paperless")
        return task_id

    async def upload_status(self, task_id: str) -> str:
        """Return if an uploaded file is pending, a success, a failure or unknown.

        A Paperless user without the permission to see tasks can still upload, so
        this is no error.
        """
        try:
            tasks = await self._get("tasks/", {"task_id": task_id})
        except PaperlessForbiddenError:
            return "unknown"
        try:
            status = tasks[0]["status"] if tasks else None
        except (KeyError, TypeError) as err:
            raise PaperlessError("Unexpected answer from Paperless") from err
        if status == "SUCCESS":
            return "success"
        return "failure" if status in ("FAILURE", "REVOKED") else "pending"

    async def _get_json(self, path: str, params: Mapping[str, str]) -> dict[str, Any]:
        data = await self._get(path, params)
        if not isinstance(data, dict):
            raise PaperlessError("Unexpected answer from Paperless")
        return data

    async def _get(self, path: str, params: Mapping[str, str]) -> Any:
        try:
            async with self._session.get(
                f"{self._url}/api/{path}",
                params=params,
                headers={**self._auth, "Accept": ACCEPT},
                timeout=JSON_TIMEOUT,
            ) as response:
                _raise_for_status(response)
                data = await response.json()
                version = response.headers.get("X-Api-Version", "")
        except (ClientError, TimeoutError) as err:
            raise PaperlessConnectionError(str(err)) from err
        except ValueError as err:
            raise PaperlessError("Unexpected answer from Paperless") from err
        self._api_version = int(version) if version.isdecimal() else 0
        return data


def _text_params(text: str, api_version: int) -> dict[str, str]:
    """Search title and content, as well as the server version allows."""
    if api_version >= API_VERSION_TEXT_SEARCH:
        return {"text": text}
    # Older servers find either parts of words but only as one coherent phrase, or
    # several words anywhere in the document. The latter has a query language,
    # whose characters and operators must not reach it.
    words = [
        word
        for word in re.findall(r"\w+", text)
        if word not in ("AND", "OR", "NOT", "ANDNOT", "ANDMAYBE", "TO")
    ]
    if len(words) > 1:
        return {"query": " ".join(words)}
    return {"title_content": text, "ordering": "-added"}


def _document(raw: dict[str, Any]) -> dict[str, Any]:
    mime_type = raw.get("mime_type") or ""
    if mime_type == "application/pdf" or raw.get("archived_file_name"):
        preview = "pdf"
    elif mime_type in ("image/gif", "image/jpeg", "image/png", "image/webp"):
        preview = "image"
    elif mime_type == "text/plain":
        preview = "text"
    else:
        preview = None
    return {
        "id": raw["id"],
        "title": raw["title"],
        "created": raw["created"],
        "added": raw.get("added"),
        "correspondent": raw.get("correspondent"),
        "document_type": raw.get("document_type"),
        "tags": raw.get("tags") or [],
        "preview": preview,
    }


def _raise_for_status(response: ClientResponse) -> None:
    if response.status == 200:
        return
    message = f"HTTP {response.status}"
    if response.status == 401:
        raise PaperlessAuthError(message)
    if response.status == 403:
        raise PaperlessForbiddenError(message)
    if response.status == 404:
        raise PaperlessNotFoundError(message)
    raise PaperlessError(message)
