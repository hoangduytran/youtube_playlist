"""Tests for playlist providers and item services."""

import asyncio
from typing import Any, Dict, Mapping

from backend.models import PlaylistItemsRequest, PlaylistRequest, SourceKind
from backend.services import PlaylistItemsService, create_playlist_registry
from backend.youtube_client import ApiCredentials, YouTubeApiClient


class FakeYouTubeClient(YouTubeApiClient):
    """Small fake for deterministic service tests."""

    def __init__(self) -> None:
        self.calls = []

    async def get_json(
        self,
        path: str,
        params: Mapping[str, Any],
        credentials: ApiCredentials,
        require_access_token: bool = False,
    ) -> Dict[str, Any]:
        """Return canned YouTube payloads."""

        self.calls.append((path, dict(params), credentials, require_access_token))
        if path == "/channels":
            return channel_payload()
        if path == "/playlists":
            return playlist_payload(params)
        if path == "/playlistItems":
            return playlist_items_payload()
        return {}

    async def post_json(
        self,
        path: str,
        params: Mapping[str, Any],
        json_body: Mapping[str, Any],
        credentials: ApiCredentials,
        require_access_token: bool = False,
    ) -> Dict[str, Any]:
        """Record write calls for interface completeness."""

        self.calls.append((path, dict(params), credentials, require_access_token))
        return {"id": "CREATED"}


def test_channel_source_loads_all_playlist_pages() -> None:
    client = FakeYouTubeClient()
    registry = create_playlist_registry(client)
    request = PlaylistRequest(source=SourceKind.CHANNEL, channel="@willhdq")

    response = asyncio.run(registry.load(request, ApiCredentials(api_key="key")))

    assert response.channel is not None
    assert response.channel.title == "Will HDQ"
    assert [playlist.id for playlist in response.playlists] == ["PLFIRST", "PLSECOND"]


def test_mine_source_requires_oauth_provider_path() -> None:
    client = FakeYouTubeClient()
    registry = create_playlist_registry(client)
    request = PlaylistRequest(source=SourceKind.MINE)

    response = asyncio.run(registry.load(request, ApiCredentials(access_token="token")))

    assert response.source == SourceKind.MINE
    assert response.playlists[0].id == "PLMINE"
    assert client.calls[-1][3] is True


def test_direct_source_falls_back_when_metadata_missing() -> None:
    client = FakeYouTubeClient()
    registry = create_playlist_registry(client)
    request = PlaylistRequest(
        source=SourceKind.DIRECT,
        playlist="https://www.youtube.com/playlist?list=PLDIRECT12345",
    )

    response = asyncio.run(registry.load(request, ApiCredentials(api_key="key")))

    assert response.playlists[0].id == "PLDIRECT12345"
    assert response.playlists[0].title == "Playlist PLDIRECT12345"


def test_playlist_items_service_normalizes_page() -> None:
    client = FakeYouTubeClient()
    service = PlaylistItemsService(client)
    request = PlaylistItemsRequest(playlist_id="PLFIRST")

    response = asyncio.run(service.load_page(request, ApiCredentials(api_key="key")))

    assert response.total_results == 1
    assert response.next_page_token == ""
    assert response.items[0].title == "Video One"
    assert response.items[0].position == 1


def channel_payload() -> Dict[str, Any]:
    """Return a minimal channels.list payload."""

    return {
        "items": [
            {
                "id": "UC1234567890123456789012",
                "snippet": {
                    "title": "Will HDQ",
                    "description": "Channel",
                    "thumbnails": {"default": {"url": "https://example.test/channel.jpg"}},
                },
                "statistics": {"subscriberCount": "42"},
            }
        ]
    }


def playlist_payload(params: Mapping[str, Any]) -> Dict[str, Any]:
    """Return playlist payloads based on request params."""

    if params.get("mine") == "true":
        return {"items": [playlist_item("PLMINE", "Mine")]}
    if params.get("id") == "PLDIRECT12345":
        return {"items": []}
    if params.get("pageToken") == "NEXT":
        return {"items": [playlist_item("PLSECOND", "Second")]}
    return {"items": [playlist_item("PLFIRST", "First")], "nextPageToken": "NEXT"}


def playlist_item(playlist_id: str, title: str) -> Dict[str, Any]:
    """Return a minimal playlist resource."""

    return {
        "id": playlist_id,
        "snippet": {
            "title": title,
            "publishedAt": "2026-01-01T00:00:00Z",
            "channelTitle": "Will HDQ",
            "thumbnails": {"medium": {"url": f"https://example.test/{playlist_id}.jpg"}},
        },
        "contentDetails": {"itemCount": 7},
        "status": {"privacyStatus": "public"},
    }


def playlist_items_payload() -> Dict[str, Any]:
    """Return a minimal playlistItems.list payload."""

    return {
        "items": [
            {
                "id": "ITEM1",
                "snippet": {
                    "title": "Video One",
                    "position": 0,
                    "resourceId": {"videoId": "VIDEO1234567"},
                    "publishedAt": "2026-01-02T00:00:00Z",
                    "videoOwnerChannelTitle": "Uploader",
                    "thumbnails": {"default": {"url": "https://example.test/video.jpg"}},
                },
                "contentDetails": {"videoId": "VIDEO1234567"},
                "status": {"privacyStatus": "public"},
            }
        ],
        "pageInfo": {"totalResults": 1, "resultsPerPage": 1},
    }
