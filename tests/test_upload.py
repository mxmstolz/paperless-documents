"""Adding documents."""

from __future__ import annotations

from http import HTTPStatus
from typing import Any
from urllib.parse import quote

from aiohttp import web
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import (
    ClientSessionGenerator,
    WebSocketGenerator,
)

from homeassistant.core import HomeAssistant

from .conftest import API_KEY, DOMAIN, URL, setup_entry

UPLOAD_URL = f"{URL}/api/documents/post_document/"
ALLOWED = {"allow_upload": True}


def allow(hass: HomeAssistant, entry: MockConfigEntry, *users: MockUser) -> None:
    """Allow uploads, and share the connection."""
    hass.config_entries.async_update_entry(
        entry, options=ALLOWED | {"shared_users": [user.id for user in users]}
    )


async def upload(http: Any, entry: MockConfigEntry, **kwargs: Any) -> Any:
    """Upload as the panel does."""
    return await http.post(
        f"/api/paperless_documents/{entry.entry_id}/upload",
        **({"data": b"%PDF-1.7", "headers": {"X-File-Name": "a.pdf"}} | kwargs),
    )


@pytest.mark.parametrize("size", [0, 20 * 1024 * 1024])
async def test_file_arrives(
    hass: HomeAssistant,
    socket_enabled: None,
    aiohttp_server: Any,
    hass_client: ClientSessionGenerator,
    size: int,
) -> None:
    """The file arrives whole, also beyond the size Home Assistant allows for forms."""
    received: dict[str, Any] = {}

    async def documents(request: web.Request) -> web.Response:
        return web.json_response({"count": 0, "next": None, "results": []})

    async def post_document(request: web.Request) -> web.Response:
        received["length"] = request.content_length
        received["auth"] = request.headers["Authorization"]
        file = (await request.post())["document"]
        received["name"] = file.filename
        received["content"] = file.file.read()
        return web.json_response("task")

    app = web.Application(client_max_size=0)
    app.router.add_get("/api/documents/", documents)
    app.router.add_post("/api/documents/post_document/", post_document)
    server = await aiohttp_server(app)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"url": str(server.make_url("")), "api_key": API_KEY, "verify_ssl": True},
        options=ALLOWED,
    )
    await setup_entry(hass, entry)

    content = b"\r\n--%PDF" + bytes(size)
    response = await upload(
        await hass_client(),
        entry,
        data=content,
        headers={"X-File-Name": quote('Müller\r\n & "Söhne" – März.pdf')},
    )
    assert (response.status, await response.json()) == (200, {"task_id": "task"})
    assert received["name"] == 'Müller   & "Söhne" – März.pdf'
    assert received["content"] == content
    assert received["auth"] == f"Token {API_KEY}"
    # Django ignores forms that do not say how long they are.
    assert received["length"] > len(content)


async def test_not_allowed(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_client: ClientSessionGenerator,
    hass_client_no_auth: ClientSessionGenerator,
    hass_read_only_user: MockUser,
    hass_read_only_access_token: str,
) -> None:
    """Uploading needs a login, a shared connection and the option."""
    paperless.post(UPLOAD_URL, json="task")
    await setup_entry(hass, entry)
    admin = await hass_client()
    guest = await hass_client(hass_read_only_access_token)

    assert (await upload(admin, entry)).status == HTTPStatus.FORBIDDEN
    allow(hass, entry)
    assert (await upload(admin, entry)).status == HTTPStatus.OK
    assert (await upload(guest, entry)).status == HTTPStatus.NOT_FOUND
    allow(hass, entry, hass_read_only_user)
    assert (await upload(guest, entry)).status == HTTPStatus.OK
    anonymous = await hass_client_no_auth()
    assert (await upload(anonymous, entry)).status == HTTPStatus.UNAUTHORIZED
    assert len([call for call in paperless.mock_calls if call[0] == "POST"]) == 2


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        ({"exc": TimeoutError()}, "cannot_connect"),
        ({"status": 301}, "paperless_error"),
        ({"status": 400}, "upload_rejected"),
        ({"status": 401}, "invalid_auth"),
        ({"status": 403}, "upload_forbidden"),
        ({"status": 413}, "upload_rejected"),
        ({"status": 500}, "paperless_error"),
        ({"text": "<html>"}, "paperless_error"),
        ({"json": {"unexpected": True}}, "paperless_error"),
    ],
)
async def test_errors(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_client: ClientSessionGenerator,
    answer: dict[str, Any],
    code: str,
) -> None:
    """The panel learns why a file was not taken."""
    paperless.post(UPLOAD_URL, **answer)
    await setup_entry(hass, entry)
    allow(hass, entry)
    response = await upload(await hass_client(), entry)
    assert response.status >= 400
    assert (await response.json())["code"] == code
    assert bool(hass.config_entries.flow.async_progress()) == (code == "invalid_auth")


async def test_name_needed(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_client: ClientSessionGenerator,
) -> None:
    """Paperless takes the title from the name."""
    await setup_entry(hass, entry)
    allow(hass, entry)
    response = await upload(await hass_client(), entry, headers={})
    assert response.status == HTTPStatus.BAD_REQUEST


@pytest.mark.parametrize(
    ("answer", "status"),
    [
        ({"json": [{"status": "STARTED"}]}, "pending"),
        ({"json": []}, "pending"),
        ({"json": [{"status": "SUCCESS"}]}, "success"),
        ({"json": [{"status": "FAILURE"}]}, "failure"),
        ({"status": 403}, "unknown"),
    ],
)
async def test_status(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
    answer: dict[str, Any],
    status: str,
) -> None:
    """The panel can wait until Paperless has processed the file."""
    paperless.get(f"{URL}/api/tasks/?task_id=task", **answer)
    await setup_entry(hass, entry)
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(
        {
            "type": "paperless_documents/upload_status",
            "entry_id": entry.entry_id,
            "task_id": "task",
        }
    )
    assert (await ws.receive_json())["result"] == {"status": status}
