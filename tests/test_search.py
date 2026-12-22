"""What reaches Paperless, and what the panel gets back."""

from __future__ import annotations

from typing import Any

from aiohttp import ClientConnectionError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from homeassistant.core import HomeAssistant

from .conftest import RAW_DOCUMENT, URL, mock_documents, setup_entry


async def search(ws: Any, entry: MockConfigEntry, **query: Any) -> dict[str, Any]:
    """Search as the panel does."""
    await ws.send_json_auto_id(
        {"type": "paperless_documents/search", "entry_id": entry.entry_id, **query}
    )
    return await ws.receive_json()


async def test_newest(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Without a search, the documents added last come first."""
    await setup_entry(hass, entry)
    result = (await search(await hass_ws_client(hass), entry))["result"]
    params = paperless.mock_calls[-1][1].query
    assert params["ordering"] == "-added"
    assert not {"text", "query", "title_content", "is_in_inbox"} & set(params)
    assert (result["count"], result["has_more"]) == (1, False)
    document = result["documents"][0]
    assert document.pop("thumbnail").startswith(
        f"/api/paperless_documents/{entry.entry_id}/7/thumb?authSig="
    )
    assert document == {
        "id": 7,
        "title": "Rechnung",
        "created": "2026-03-01",
        "added": "2026-03-02T10:00:00Z",
        "correspondent": 3,
        "document_type": 4,
        "tags": [1, 2],
        "preview": "pdf",
    }


async def test_all_filters(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """All filters apply together with the search."""
    await setup_entry(hass, entry)
    await search(
        await hass_ws_client(hass),
        entry,
        text=" Strom ",
        tags=[1, 2],
        correspondent=3,
        document_type=4,
        storage_path=5,
        created_from="2026-01-01",
        created_to="2026-12-31",
        inbox=True,
        page=2,
    )
    params = dict(paperless.mock_calls[-1][1].query)
    params.pop("fields")
    assert params == {
        "text": "Strom",
        "tags__id__all": "1,2",
        "correspondent__id": "3",
        "document_type__id": "4",
        "storage_path__id": "5",
        "created__date__gte": "2026-01-01",
        "created__date__lte": "2026-12-31",
        "is_in_inbox": "true",
        "page": "2",
        "page_size": "25",
    }


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Stadtw", {"title_content": "Stadtw", "ordering": "-added"}),
        ("Strom 2026", {"query": "Strom 2026"}),
        ("title:x* OR (Müller)", {"query": "title x Müller"}),
    ],
)
async def test_text_on_older_servers(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
    text: str,
    expected: dict[str, str],
) -> None:
    """Paperless 2 has no index for parts of words."""
    mock_documents(aioclient_mock, api_version="9")
    await setup_entry(hass, entry)
    await search(await hass_ws_client(hass), entry, text=text)
    params = aioclient_mock.mock_calls[-1][1].query
    assert {
        key: params[key]
        for key in ("text", "query", "title_content", "ordering")
        if key in params
    } == expected


@pytest.mark.parametrize(
    ("change", "preview"),
    [
        ({}, "pdf"),
        ({"mime_type": "image/png"}, "image"),
        ({"mime_type": "image/png", "archived_file_name": "a.pdf"}, "pdf"),
        ({"mime_type": "text/plain"}, "text"),
        ({"mime_type": "image/svg+xml"}, None),
        ({"mime_type": "text/html"}, None),
    ],
)
async def test_document(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
    change: dict[str, str],
    preview: str | None,
) -> None:
    """A document says how it can be displayed."""
    paperless.get(f"{URL}/api/documents/7/", json=RAW_DOCUMENT | change)
    await setup_entry(hass, entry)
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(
        {
            "type": "paperless_documents/document",
            "entry_id": entry.entry_id,
            "document_id": 7,
        }
    )
    assert (await ws.receive_json())["result"]["preview"] == preview


async def test_labels(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """All pages are loaded, and a missing permission is no error."""

    def page(number: int, following: str | None) -> dict[str, Any]:
        tag = {
            "id": number,
            "name": f"Tag {number}",
            "color": "#fff",
            "text_color": "#000",
        }
        return {"count": 2, "next": following, "results": [tag]}

    query = "page_size=1000&ordering=name"
    paperless.get(f"{URL}/api/tags/?page=1&{query}", json=page(1, "more"))
    paperless.get(f"{URL}/api/tags/?page=2&{query}", json=page(2, None))
    paperless.get(
        f"{URL}/api/correspondents/",
        json={"count": 1, "next": None, "results": [{"id": 3, "name": "Stadtwerke"}]},
    )
    paperless.get(f"{URL}/api/document_types/", status=403)
    paperless.get(
        f"{URL}/api/storage_paths/",
        json={"count": 1, "next": None, "results": [{"id": 5, "name": "Verträge"}]},
    )
    await setup_entry(hass, entry)
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(
        {"type": "paperless_documents/labels", "entry_id": entry.entry_id}
    )
    result = (await ws.receive_json())["result"]
    assert [tag["name"] for tag in result["tags"]] == ["Tag 1", "Tag 2"]
    assert result["correspondents"] == [
        {"id": 3, "name": "Stadtwerke", "color": None, "text_color": None}
    ]
    assert result["document_types"] == []
    assert result["storage_paths"] == [
        {"id": 5, "name": "Verträge", "color": None, "text_color": None}
    ]


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        ({"exc": ClientConnectionError()}, "cannot_connect"),
        ({"exc": TimeoutError()}, "cannot_connect"),
        ({"status": 401}, "invalid_auth"),
        ({"status": 500}, "paperless_error"),
        ({"text": "<html>", "json": None}, "paperless_error"),
        ({"json": {"unexpected": True}}, "paperless_error"),
        ({"json": []}, "paperless_error"),
    ],
)
async def test_errors(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    paperless: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
    answer: dict[str, Any],
    code: str,
) -> None:
    """The panel learns what went wrong."""
    await setup_entry(hass, entry)
    ws = await hass_ws_client(hass)
    paperless.clear_requests()
    mock_documents(paperless, **answer)
    assert (await search(ws, entry))["error"]["code"] == code
    assert bool(hass.config_entries.flow.async_progress()) == (code == "invalid_auth")
