"""Polymorphic playlist source providers."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Mapping, Optional

from backend.errors import AppError, NotFoundError
from backend.models import (
    ChannelSummary,
    PlaylistRequest,
    PlaylistSourceResponse,
    PlaylistSummary,
    SourceKind,
)
from backend.normalizers import (
    make_fallback_playlist,
    normalize_channel,
    normalize_playlist,
)
from backend.utils import DEFAULT_CHANNEL, extract_playlist_id, parse_channel_input
from backend.youtube_client import ApiCredentials, YouTubeApiClient


class PlaylistSource(ABC):
    """Base interface for any playlist source."""

    source: SourceKind

    @abstractmethod
    async def load(
        self,
        request: PlaylistRequest,
        credentials: ApiCredentials,
    ) -> PlaylistSourceResponse:
        """Load playlists for this source."""


class BasePlaylistSource(PlaylistSource):
    """Shared YouTube playlist loading behavior."""

    def __init__(self, youtube_client: YouTubeApiClient) -> None:
        self.youtube_client = youtube_client

    async def fetch_playlist_pages(
        self,
        params: Mapping[str, Any],
        credentials: ApiCredentials,
        require_access_token: bool = False,
    ) -> List[PlaylistSummary]:
        """Fetch and normalize all pages from playlists.list."""

        raw_items: List[Mapping[str, Any]] = []
        page_token = ""
        while True:
            data = await self.youtube_client.get_json(
                "/playlists",
                {**params, "pageToken": page_token},
                credentials,
                require_access_token=require_access_token,
            )
            raw_items.extend(get_list_items(data))
            page_token = str(data.get("nextPageToken") or "")
            if not page_token:
                return [normalize_playlist(item) for item in raw_items]


class ChannelPlaylistSource(BasePlaylistSource):
    """Load public playlists for a channel handle or ID."""

    source = SourceKind.CHANNEL

    async def load(
        self,
        request: PlaylistRequest,
        credentials: ApiCredentials,
    ) -> PlaylistSourceResponse:
        """Load playlists for a public channel."""

        channel = await self.resolve_channel(request.channel or DEFAULT_CHANNEL, credentials)
        playlists = await self.fetch_playlist_pages(
            {
                "part": "snippet,contentDetails,status",
                "channelId": channel.id,
                "maxResults": "50",
            },
            credentials,
        )
        return PlaylistSourceResponse(
            source=self.source,
            channel=channel,
            playlists=playlists,
        )

    async def resolve_channel(
        self,
        channel_input: str,
        credentials: ApiCredentials,
    ) -> ChannelSummary:
        """Resolve a handle, channel URL, username URL, or channel ID."""

        identifier = parse_channel_input(channel_input)
        data = await self.youtube_client.get_json(
            "/channels",
            {
                "part": "snippet,statistics",
                "maxResults": "1",
                **identifier.to_query_params(),
            },
            credentials,
        )
        items = get_list_items(data)
        if not items:
            raise NotFoundError(f"No YouTube channel found for {channel_input}.")
        return normalize_channel(items[0])


class MinePlaylistSource(BasePlaylistSource):
    """Load playlists owned by the authenticated user."""

    source = SourceKind.MINE

    async def load(
        self,
        request: PlaylistRequest,
        credentials: ApiCredentials,
    ) -> PlaylistSourceResponse:
        """Load authenticated user's playlists."""

        playlists = await self.fetch_playlist_pages(
            {
                "part": "snippet,contentDetails,status",
                "mine": "true",
                "maxResults": "50",
            },
            credentials,
            require_access_token=True,
        )
        return PlaylistSourceResponse(source=self.source, playlists=playlists)


class DirectPlaylistSource(BasePlaylistSource):
    """Load one playlist by URL or ID."""

    source = SourceKind.DIRECT

    async def load(
        self,
        request: PlaylistRequest,
        credentials: ApiCredentials,
    ) -> PlaylistSourceResponse:
        """Load direct playlist metadata."""

        playlist_id = extract_playlist_id(request.playlist or "")
        if not playlist_id:
            raise AppError("Enter a playlist URL or ID.")
        data = await self.youtube_client.get_json(
            "/playlists",
            {
                "part": "snippet,contentDetails,status",
                "id": playlist_id,
                "maxResults": "1",
            },
            credentials,
        )
        playlists = self.normalize_direct_playlist(playlist_id, data)
        return PlaylistSourceResponse(source=self.source, playlists=playlists)

    def normalize_direct_playlist(
        self,
        playlist_id: str,
        data: Mapping[str, Any],
    ) -> List[PlaylistSummary]:
        """Normalize direct playlist metadata with a fallback."""

        items = get_list_items(data)
        if not items:
            return [make_fallback_playlist(playlist_id)]
        return [normalize_playlist(items[0])]


def get_list_items(data: Mapping[str, Any]) -> List[Mapping[str, Any]]:
    """Return list payload items when available."""

    items = data.get("items")
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, Mapping)]

