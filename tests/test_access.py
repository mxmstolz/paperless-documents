"""Who gets to see documents, and that the API key stays on the server."""

from __future__ import annotations

from http import HTTPStatus

from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import (
    ClientSessionGenerator,
    WebSocketGenerator,
)

from homeassistant.components.frontend import DATA_PANELS
from homeassistant.core import HomeAssistant

from .conftest import API_KEY, URL, setup_entry

COMMANDS = (
    {"type": "paperless_documents/labels"},
    {"type": "paperless_documents/search"},
    {"type": "paperless_documents/document", "document_id": 7},
    {"type": "paperless_documents/upload_status", "task_id": "task"},
)


def mock_file(mock: AiohttpClientMocker, kind: str = "preview", **kwargs) -> None:
    """Answer requests for a file."""
    mock.get(
        f"{URL}/api/documents/7/{kind}/",
        **(
            {
                "content": b"%PDF-1.7",
                "headers": {
                    "Content-Type": "application/pdf",
                    "Content-Disposition": 'inline; filename="a.pdf"; '
                    "filename*=utf-8''%C3%A4.pdf",
                },
            }
            | kwargs
        ),
    )


def share(hass: HomeAssistant, entry: MockConfigEntry, *users: MockUser) -> None:
    """Share a connection."""
    hass.config_entries.async_update_entry(
        entry, options={"shared_users": [user.id for user in users]}
    )


async def test_not_shared(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
    hass_client: ClientSessionGenerator,
    hass_read_only_access_token: str,
) -> None:
    """Other users see nothing, not even that the connection exists."""
    mock_file(paperless)
    await setup_entry(hass, entry)
    requests = paperless.call_count
    ws = await hass_ws_client(hass, hass_read_only_access_token)

    await ws.send_json_auto_id({"type": "paperless_documents/connections"})
    assert (await ws.receive_json())["result"] == []
    for command in COMMANDS:
        await ws.send_json_auto_id({**command, "entry_id": entry.entry_id})
        assert (await ws.receive_json())["error"]["code"] == "not_found"

    http = await hass_client(hass_read_only_access_token)
    path = f"/api/paperless_documents/{entry.entry_id}/7/preview"
    assert (await http.get(path)).status == HTTPStatus.NOT_FOUND
    assert paperless.call_count == requests


async def test_shared_and_revoked(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
    hass_client_no_auth: ClientSessionGenerator,
    hass_read_only_user: MockUser,
    hass_read_only_access_token: str,
) -> None:
    """Sharing gives access; revoking also ends links that were already signed."""
    mock_file(paperless)
    mock_file(paperless, "thumb", headers={"Content-Type": "image/webp"})
    await setup_entry(hass, entry)
    share(hass, entry, hass_read_only_user)
    ws = await hass_ws_client(hass, hass_read_only_access_token)

    await ws.send_json_auto_id({"type": "paperless_documents/connections"})
    assert (await ws.receive_json())["result"] == [
        {
            "entry_id": entry.entry_id,
            "title": "Paperless",
            "available": True,
            "can_upload": False,
        }
    ]
    await ws.send_json_auto_id(
        {"type": "paperless_documents/search", "entry_id": entry.entry_id}
    )
    thumbnail = (await ws.receive_json())["result"]["documents"][0]["thumbnail"]

    http = await hass_client_no_auth()
    assert (await http.get(thumbnail)).status == HTTPStatus.OK
    share(hass, entry)
    assert (await http.get(thumbnail)).status == HTTPStatus.NOT_FOUND


async def test_login_needed(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    """Without a login there are no files."""
    await setup_entry(hass, entry)
    http = await hass_client_no_auth()
    path = f"/api/paperless_documents/{entry.entry_id}/7/preview"
    assert (await http.get(path)).status == HTTPStatus.UNAUTHORIZED


async def test_panel_follows_sharing(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_read_only_user: MockUser,
) -> None:
    """The panel is for administrators until something is shared."""
    await setup_entry(hass, entry)
    assert hass.data[DATA_PANELS]["paperless"].require_admin

    share(hass, entry, hass_read_only_user)
    await hass.config_entries.async_reload(entry.entry_id)
    assert not hass.data[DATA_PANELS]["paperless"].require_admin

    await hass.config_entries.async_remove(entry.entry_id)
    assert "paperless" not in hass.data[DATA_PANELS]


async def test_file(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_client: ClientSessionGenerator,
) -> None:
    """Files are passed through with their name, but without the API key."""
    mock_file(paperless)
    mock_file(paperless, "download")
    await setup_entry(hass, entry)
    http = await hass_client()
    base = f"/api/paperless_documents/{entry.entry_id}"

    response = await http.get(f"{base}/7/preview")
    assert await response.read() == b"%PDF-1.7"
    assert response.headers["Content-Disposition"].startswith("inline;")
    assert response.headers["Cache-Control"] == "private, no-store"
    assert API_KEY not in str(response.headers)
    assert paperless.mock_calls[-1][3]["Authorization"] == f"Token {API_KEY}"

    response = await http.get(f"{base}/7/download")
    assert response.headers["Content-Disposition"] == (
        "attachment; filename=\"a.pdf\"; filename*=utf-8''%C3%A4.pdf"
    )

    assert (await http.get(f"{base}/7/metadata")).status == HTTPStatus.NOT_FOUND
    assert (await http.get("/api/paperless_documents/x/7/preview")).status == 404


async def test_file_with_scripts_is_not_displayed(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_client: ClientSessionGenerator,
) -> None:
    """A web page among the documents must not run in Home Assistant."""
    mock_file(paperless, headers={"Content-Type": "text/html"})
    await setup_entry(hass, entry)
    http = await hass_client()
    response = await http.get(f"/api/paperless_documents/{entry.entry_id}/7/preview")
    assert response.headers["Content-Disposition"] == "attachment"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


async def test_file_errors(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_client: ClientSessionGenerator,
) -> None:
    """Errors of Paperless become fitting errors of Home Assistant."""
    await setup_entry(hass, entry)
    http = await hass_client()
    path = f"/api/paperless_documents/{entry.entry_id}/7/preview"
    for theirs, ours in ((404, 404), (500, 502), (401, 502)):
        paperless.clear_requests()
        mock_file(paperless, status=theirs)
        assert (await http.get(path)).status == ours
    # The rejected API key makes Home Assistant ask for a new one.
    assert [
        flow["context"]["source"] for flow in hass.config_entries.flow.async_progress()
    ] == ["reauth"]
