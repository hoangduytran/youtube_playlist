"""Parsing helpers for YouTube handles, channel IDs, and playlist IDs."""

from dataclasses import dataclass
import re
from typing import Dict
from urllib.parse import parse_qs, urlparse


DEFAULT_CHANNEL = "@willhdq"
PLAYLIST_ID_RE = re.compile(r"((?:PL|UU|LL|FL|OLAK5uy_|RD)[A-Za-z0-9_-]{10,})")
CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{20,}$")
PLAYLIST_PLACEHOLDERS = frozenset(("PLAYLIST_URL_OR_ID", "playlist_url_or_id"))


@dataclass(frozen=True)
class ChannelIdentifier:
    """Parsed channel identifier with a matching YouTube API query key."""

    kind: str
    value: str

    @property
    def query_key(self) -> str:
        """Return the YouTube API filter key for this identifier."""

        return {
            "id": "id",
            "username": "forUsername",
            "handle": "forHandle",
        }[self.kind]

    def to_query_params(self) -> Dict[str, str]:
        """Return query parameters for channels.list."""

        return {self.query_key: self.value}


def parse_channel_input(raw_input: str) -> ChannelIdentifier:
    """Parse a channel URL, handle, username URL, or channel ID."""

    raw = (raw_input or DEFAULT_CHANNEL).strip()
    parsed = urlparse(raw)
    if parsed.scheme and parsed.netloc:
        return parse_channel_url(parsed)
    if CHANNEL_ID_RE.match(raw):
        return ChannelIdentifier("id", raw)
    if raw.startswith("@"):
        return ChannelIdentifier("handle", raw)
    return ChannelIdentifier("handle", f"@{raw}")


def parse_channel_url(parsed_url) -> ChannelIdentifier:
    """Parse the path portion of a YouTube channel URL."""

    parts = [part for part in parsed_url.path.split("/") if part]
    if len(parts) >= 2 and parts[0] == "channel":
        return ChannelIdentifier("id", parts[1])
    if len(parts) >= 2 and parts[0] == "user":
        return ChannelIdentifier("username", parts[1])
    if parts and parts[0].startswith("@"):
        return ChannelIdentifier("handle", parts[0])
    return ChannelIdentifier("handle", DEFAULT_CHANNEL)


def extract_playlist_id(raw_input: str) -> str:
    """Extract a playlist ID from a URL or raw ID."""

    raw = (raw_input or "").strip()
    if raw in PLAYLIST_PLACEHOLDERS:
        return ""
    parsed = urlparse(raw)
    if parsed.scheme and parsed.netloc:
        query = parse_qs(parsed.query)
        values = query.get("list", [])
        if values:
            return values[0]
    match = PLAYLIST_ID_RE.search(raw)
    return match.group(1) if match else ""
