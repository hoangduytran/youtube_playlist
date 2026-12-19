"""YouTube Data API client abstractions."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional

import httpx

from backend.errors import CredentialsError, YouTubeApiError


@dataclass(frozen=True)
class ApiCredentials:
    """Credentials supplied by environment or browser request headers."""

    api_key: Optional[str] = None
    access_token: Optional[str] = None


class YouTubeApiClient(ABC):
    """Small interface for YouTube API access."""

    @abstractmethod
    async def get_json(
        self,
        path: str,
        params: Mapping[str, Any],
        credentials: ApiCredentials,
        require_access_token: bool = False,
    ) -> Dict[str, Any]:
        """Return decoded JSON from a YouTube API endpoint."""

    @abstractmethod
    async def post_json(
        self,
        path: str,
        params: Mapping[str, Any],
        json_body: Mapping[str, Any],
        credentials: ApiCredentials,
        require_access_token: bool = False,
    ) -> Dict[str, Any]:
        """Post JSON to a YouTube API endpoint and return decoded JSON."""


class HttpYouTubeApiClient(YouTubeApiClient):
    """HTTP implementation of the YouTube API client."""

    def __init__(
        self,
        api_base_url: str,
        server_api_key: str,
        http_client: httpx.AsyncClient,
    ) -> None:
        self.api_base_url = api_base_url
        self.server_api_key = server_api_key
        self.http_client = http_client

    async def get_json(
        self,
        path: str,
        params: Mapping[str, Any],
        credentials: ApiCredentials,
        require_access_token: bool = False,
    ) -> Dict[str, Any]:
        """Return decoded JSON from a YouTube API endpoint."""

        return await self.request_json(
            "GET",
            path,
            params,
            {},
            credentials,
            require_access_token=require_access_token,
        )

    async def post_json(
        self,
        path: str,
        params: Mapping[str, Any],
        json_body: Mapping[str, Any],
        credentials: ApiCredentials,
        require_access_token: bool = False,
    ) -> Dict[str, Any]:
        """Post JSON to a YouTube API endpoint and return decoded JSON."""

        return await self.request_json(
            "POST",
            path,
            params,
            json_body,
            credentials,
            require_access_token=require_access_token,
        )

    async def request_json(
        self,
        method: str,
        path: str,
        params: Mapping[str, Any],
        json_body: Mapping[str, Any],
        credentials: ApiCredentials,
        require_access_token: bool = False,
    ) -> Dict[str, Any]:
        """Send a YouTube API request and decode the JSON response."""

        request_params = clean_params(params)
        headers = build_auth_headers(credentials, require_access_token)
        if not headers:
            api_key = credentials.api_key or self.server_api_key
            if not api_key:
                raise CredentialsError("Add an API key or connect Google.")
            request_params["key"] = api_key

        try:
            response = await self.http_client.request(
                method,
                f"{self.api_base_url}/{path.lstrip('/')}",
                params=request_params,
                json=dict(json_body) if json_body else None,
                headers=headers,
            )
        except httpx.HTTPError as exc:
            raise YouTubeApiError(
                str(exc),
                status_code=502,
                code="youtube_request_failed",
            ) from exc
        data = parse_response_json(response)
        if response.status_code >= 400:
            raise build_youtube_error(response, data)
        return data


def clean_params(params: Mapping[str, Any]) -> Dict[str, Any]:
    """Drop empty query parameters."""

    return {
        key: value
        for key, value in params.items()
        if value is not None and value != ""
    }


def build_auth_headers(
    credentials: ApiCredentials,
    require_access_token: bool,
) -> Dict[str, str]:
    """Build Authorization headers or raise when OAuth is required."""

    if credentials.access_token:
        return {"Authorization": f"Bearer {credentials.access_token}"}
    if require_access_token:
        raise CredentialsError("Connect Google to load account playlists.")
    return {}


def parse_response_json(response: httpx.Response) -> Dict[str, Any]:
    """Decode a JSON response body."""

    try:
        data = response.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def build_youtube_error(response: httpx.Response, data: Mapping[str, Any]) -> YouTubeApiError:
    """Create a useful error from YouTube's error response shape."""

    error = data.get("error")
    if isinstance(error, Mapping):
        message = str(error.get("message") or response.reason_phrase)
        details = error.get("errors")
        code = extract_error_code(details)
        return YouTubeApiError(message, status_code=response.status_code, code=code)
    return YouTubeApiError(response.reason_phrase, status_code=response.status_code)


def extract_error_code(details: Any) -> str:
    """Return YouTube's detailed error reason when available."""

    if isinstance(details, list) and details and isinstance(details[0], Mapping):
        return str(details[0].get("reason") or "youtube_api_error")
    return "youtube_api_error"
