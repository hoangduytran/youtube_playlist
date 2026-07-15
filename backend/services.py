"""Application services built from narrow polymorphic contracts."""

from typing import Iterable

from backend.errors import AppError
from backend.models import (
    PlaylistItemsRequest,
    PlaylistItemsResponse,
    PlaylistRequest,
    PlaylistSourceResponse,
    SourceKind,
)
from backend.normalizers import normalize_playlist_item
from backend.providers import (
    ChannelPlaylistSource,
    DirectPlaylistSource,
    MinePlaylistSource,
    PlaylistSource,
)
from backend.youtube_client import ApiCredentials, YouTubeApiClient


class PlaylistSourceRegistry:
    """Dispatch playlist loading to registered source providers."""

    def __init__(self, sources: Iterable[PlaylistSource]) -> None:
        self.sources = {source.source: source for source in sources}

    async def load(
        self,
        request: PlaylistRequest,
        credentials: ApiCredentials,
    ) -> PlaylistSourceResponse:
        """Load playlists using the provider matching the request source."""

        source = self.sources.get(request.source)
        if not source:
            raise AppError(f"Unsupported playlist source: {request.source}")
        return await source.load(request, credentials)


class PlaylistItemsService:
    """Load playlist item pages."""

    def __init__(self, youtube_client: YouTubeApiClient) -> None:
        self.youtube_client = youtube_client

    async def load_page(
        self,
        request: PlaylistItemsRequest,
        credentials: ApiCredentials,
    ) -> PlaylistItemsResponse:
        """Load and normalize one playlistItems.list page."""

        data = await self.youtube_client.get_json(
            "/playlistItems",
            {
                "part": "snippet,contentDetails,status",
                "playlistId": request.playlist_id,
                "pageToken": request.page_token,
                "maxResults": request.max_results,
            },
            credentials,
        )
        return build_playlist_items_response(request, data)


def build_playlist_items_response(
    request: PlaylistItemsRequest,
    data,
) -> PlaylistItemsResponse:
    """Build a playlist items response from YouTube payload data."""

    raw_items = data.get("items") if isinstance(data, dict) else []
    items = [
        normalize_playlist_item(item, request.playlist_id, index + 1)
        for index, item in enumerate(raw_items or [])
        if isinstance(item, dict)
    ]
    page_info = data.get("pageInfo", {}) if isinstance(data, dict) else {}
    return PlaylistItemsResponse(
        playlist_id=request.playlist_id,
        items=items,
        next_page_token=str(data.get("nextPageToken") or "") if isinstance(data, dict) else "",
        total_results=int(page_info.get("totalResults") or 0),
        results_per_page=int(page_info.get("resultsPerPage") or len(items)),
    )


def create_playlist_registry(youtube_client: YouTubeApiClient) -> PlaylistSourceRegistry:
    """Create the registry with all playlist source providers."""

    return PlaylistSourceRegistry(
        [
            ChannelPlaylistSource(youtube_client),
            MinePlaylistSource(youtube_client),
            DirectPlaylistSource(youtube_client),
        ]
    )

