"""Application configuration."""

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Tuple

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    youtube_api_key: str
    youtube_api_base_url: str
    auth_dir: Path
    client_secret_file: Path
    token_file: Path
    session_secret: str
    oauth_redirect_uri: str
    oauth_scopes: Tuple[str, ...]
    statics_dir: Path
    ui_dir: Path
    http_timeout_seconds: float

    @property
    def has_api_key(self) -> bool:
        """Return whether the server has a configured YouTube API key."""

        return bool(self.youtube_api_key)

    @property
    def has_client_secret(self) -> bool:
        """Return whether the Google OAuth client secret file exists."""

        return self.client_secret_file.is_file()

    @property
    def has_session_secret(self) -> bool:
        """Return whether cookie session signing is configured."""

        return bool(self.session_secret)


def get_settings() -> Settings:
    """Build settings from the current environment."""

    project_dir = Path(__file__).resolve().parent.parent
    load_dotenv(project_dir / ".env")
    auth_dir = project_dir / os.getenv("YOUTUBE_AUTH_DIR", "auth")
    return Settings(
        youtube_api_key=os.getenv("YOUTUBE_API_KEY", "").strip(),
        youtube_api_base_url=os.getenv(
            "YOUTUBE_API_BASE_URL",
            "https://www.googleapis.com/youtube/v3",
        ).rstrip("/"),
        auth_dir=auth_dir,
        client_secret_file=auth_dir / "client_secret.json",
        token_file=auth_dir / "token.json",
        session_secret=os.getenv("SESSION_SECRET", "").strip(),
        oauth_redirect_uri=os.getenv(
            "OAUTH_REDIRECT_URI",
            "http://localhost:8000/oauth/callback",
        ).strip(),
        oauth_scopes=("https://www.googleapis.com/auth/youtube.readonly",),
        statics_dir=project_dir / "frontend" / "statics",
        ui_dir=project_dir / "frontend" / "ui",
        http_timeout_seconds=float(os.getenv("YOUTUBE_HTTP_TIMEOUT", "20")),
    )
