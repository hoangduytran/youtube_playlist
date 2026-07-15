"""Normalize YouTube API payloads into frontend response models."""

from typing import Any, Dict, Mapping

from backend.models import ChannelSummary, PlaylistSummary, VideoSummary


THUMBNAIL_ORDER = ("maxres", "standard", "high", "medium", "default")


def as_dict(value: Any) -> Dict[str, Any]:
    """Return a dictionary when the input is mapping-like."""

    return dict(value) if isinstance(value, Mapping) else {}


def pick_thumbnail(thumbnails: Any) -> str:
    """Pick the highest quality thumbnail URL available."""

    thumb_map = as_dict(thumbnails)
    for name in THUMBNAIL_ORDER:
        candidate = as_dict(thumb_map.get(name))
        url = candidate.get("url")
        if url:
            return str(url)
    return ""


def normalize_channel(item: Mapping[str, Any]) -> ChannelSummary:
    """Convert a channel resource into a ChannelSummary."""

    snippet = as_dict(item.get("snippet"))
    statistics = as_dict(item.get("statistics"))
    channel_id = str(item.get("id", ""))
    return ChannelSummary(
        id=channel_id,
        title=str(snippet.get("title") or channel_id),
        description=str(snippet.get("description") or ""),
        thumbnail=pick_thumbnail(snippet.get("thumbnails")),
        subscriber_count=str(statistics.get("subscriberCount") or ""),
        url=f"https://www.youtube.com/channel/{channel_id}",
    )


def normalize_playlist(item: Mapping[str, Any]) -> PlaylistSummary:
    """Convert a playlist resource into a PlaylistSummary."""

    snippet = as_dict(item.get("snippet"))
    content_details = as_dict(item.get("contentDetails"))
    status = as_dict(item.get("status"))
    playlist_id = str(item.get("id", ""))
    return PlaylistSummary(
        id=playlist_id,
        title=str(snippet.get("title") or "Untitled playlist"),
        description=str(snippet.get("description") or ""),
        channel_title=str(snippet.get("channelTitle") or ""),
        published_at=str(snippet.get("publishedAt") or ""),
        thumb=pick_thumbnail(snippet.get("thumbnails")),
        item_count=int(content_details.get("itemCount") or 0),
        privacy_status=str(status.get("privacyStatus") or ""),
        url=f"https://www.youtube.com/playlist?list={playlist_id}",
    )


def make_fallback_playlist(playlist_id: str) -> PlaylistSummary:
    """Create a minimal playlist summary when metadata is unavailable."""

    return PlaylistSummary(
        id=playlist_id,
        title=f"Playlist {playlist_id}",
        url=f"https://www.youtube.com/playlist?list={playlist_id}",
    )


def normalize_playlist_item(
    item: Mapping[str, Any],
    playlist_id: str,
    fallback_position: int,
) -> VideoSummary:
    """Convert a playlistItem resource into a VideoSummary."""

    snippet = as_dict(item.get("snippet"))
    resource_id = as_dict(snippet.get("resourceId"))
    content_details = as_dict(item.get("contentDetails"))
    status = as_dict(item.get("status"))
    video_id = str(resource_id.get("videoId") or content_details.get("videoId") or "")
    position = parse_position(snippet.get("position"), fallback_position)
    return VideoSummary(
        playlist_item_id=str(item.get("id") or ""),
        playlist_id=playlist_id,
        video_id=video_id,
        position=position,
        title=str(snippet.get("title") or "(Deleted or private video)"),
        description=str(snippet.get("description") or ""),
        channel_title=str(snippet.get("videoOwnerChannelTitle") or snippet.get("channelTitle") or ""),
        published_at=str(snippet.get("publishedAt") or ""),
        thumb=pick_thumbnail(snippet.get("thumbnails")),
        status=str(status.get("privacyStatus") or ""),
        url=build_video_url(video_id, playlist_id, position),
    )


def parse_position(raw_position: Any, fallback_position: int) -> int:
    """Convert YouTube's zero-based position to a one-based row number."""

    if isinstance(raw_position, int):
        return raw_position + 1
    return fallback_position


def build_video_url(video_id: str, playlist_id: str, position: int) -> str:
    """Build the best YouTube URL for a playlist item."""

    if not video_id:
        return f"https://www.youtube.com/playlist?list={playlist_id}"
    return f"https://www.youtube.com/watch?v={video_id}&list={playlist_id}&index={position}"

