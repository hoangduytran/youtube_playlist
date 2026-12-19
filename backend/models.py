"""Pydantic models for API requests and responses."""

from enum import Enum
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class SourceKind(str, Enum):
    """Supported playlist source types."""

    CHANNEL = "channel"
    MINE = "mine"
    DIRECT = "direct"


class PlaylistRequest(BaseModel):
    """Request for loading playlists from one source."""

    source: SourceKind
    channel: Optional[str] = None
    playlist: Optional[str] = None


class PlaylistItemsRequest(BaseModel):
    """Request for one page of playlist videos."""

    playlist_id: str = Field(..., min_length=1)
    page_token: str = ""
    max_results: int = Field(default=50, ge=1, le=50)


class ServerSettings(BaseModel):
    """Settings safe to expose to the browser."""

    has_api_key: bool
    has_client_secret: bool
    has_session_secret: bool
    oauth_redirect_uri: str


class AuthStatus(BaseModel):
    """Current local OAuth status."""

    authorized: bool
    has_client_secret: bool
    has_session_secret: bool
    login_url: str = "/login"
    logout_url: str = "/logout"


class ChannelSummary(BaseModel):
    """Small channel record used by the frontend."""

    id: str
    title: str
    description: str = ""
    thumbnail: str = ""
    subscriber_count: str = ""
    url: str


class PlaylistSummary(BaseModel):
    """Small playlist record used by the frontend."""

    id: str
    title: str
    description: str = ""
    channel_title: str = ""
    published_at: str = ""
    thumb: str = ""
    item_count: int = 0
    privacy_status: str = ""
    url: str


class VideoSummary(BaseModel):
    """Small playlist item record used by the frontend."""

    playlist_item_id: str
    playlist_id: str
    video_id: str = ""
    position: int
    title: str
    description: str = ""
    channel_title: str = ""
    published_at: str = ""
    thumb: str = ""
    status: str = ""
    url: str


class PlaylistSourceResponse(BaseModel):
    """Response for playlist source loading."""

    source: SourceKind
    channel: Optional[ChannelSummary] = None
    playlists: List[PlaylistSummary]


class PlaylistItemsResponse(BaseModel):
    """Response for one page of playlist videos."""

    playlist_id: str
    items: List[VideoSummary]
    next_page_token: str = ""
    total_results: int = 0
    results_per_page: int = 0


class TitleTranslationRequest(BaseModel):
    """Titles to translate into a target language."""

    titles: List[str] = Field(default_factory=list, max_length=500)
    target: Literal["en", "vi"] = "en"


class TitleTranslationResponse(BaseModel):
    """Translations keyed by original title."""

    target: str
    translations: Dict[str, str]
    # Titles not translated this time (rate limit or failure); the client may retry them.
    pending: List[str] = Field(default_factory=list)
    # Non-zero when Google is rate-limiting: wait this long before asking again.
    retry_after_seconds: float = 0.0
