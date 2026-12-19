"""Tests for local OAuth credential storage."""

import os
from pathlib import Path

import pytest

from backend.config import Settings
from backend.errors import OAuthFlowError
from backend.oauth_service import (
    CredentialStore,
    GoogleOAuthService,
    allow_local_insecure_transport,
)


class SerializableCredentials:
    """Tiny credential stand-in for write-only store tests."""

    def __init__(self, payload: str) -> None:
        self.payload = payload

    def to_json(self) -> str:
        """Return serialized credentials."""

        return self.payload


def test_missing_token_file_returns_none(tmp_path: Path) -> None:
    store = CredentialStore(tmp_path / "token.json", ("scope",))

    assert store.load_credentials() is None


def test_invalid_token_file_returns_none(tmp_path: Path) -> None:
    token_file = tmp_path / "token.json"
    token_file.write_text("{not-json", encoding="utf-8")
    store = CredentialStore(token_file, ("scope",))

    assert store.load_credentials() is None


def test_save_and_clear_credentials(tmp_path: Path) -> None:
    token_file = tmp_path / "token.json"
    store = CredentialStore(token_file, ("scope",))

    store.save_credentials(SerializableCredentials('{"token": "redacted"}'))
    assert token_file.is_file()

    store.clear_credentials()
    assert not token_file.exists()


def test_localhost_oauth_redirect_allows_insecure_transport(monkeypatch) -> None:
    monkeypatch.delenv("OAUTHLIB_INSECURE_TRANSPORT", raising=False)

    allow_local_insecure_transport("http://localhost:8000/oauth/callback")

    assert os.environ["OAUTHLIB_INSECURE_TRANSPORT"] == "1"


def test_non_local_oauth_redirect_does_not_allow_insecure_transport(monkeypatch) -> None:
    monkeypatch.delenv("OAUTHLIB_INSECURE_TRANSPORT", raising=False)

    allow_local_insecure_transport("http://example.com/oauth/callback")

    assert "OAUTHLIB_INSECURE_TRANSPORT" not in os.environ


def test_callback_requires_code_verifier(tmp_path: Path) -> None:
    settings = Settings(
        youtube_api_key="",
        youtube_api_base_url="https://www.googleapis.com/youtube/v3",
        auth_dir=tmp_path,
        client_secret_file=tmp_path / "client_secret.json",
        token_file=tmp_path / "token.json",
        session_secret="session",
        oauth_redirect_uri="http://localhost:8000/oauth/callback",
        oauth_scopes=("scope",),
        statics_dir=tmp_path,
        ui_dir=tmp_path,
        http_timeout_seconds=20,
        title_translation_cache_file=tmp_path / "title_translations.json",
    )
    service = GoogleOAuthService(
        settings,
        CredentialStore(settings.token_file, settings.oauth_scopes),
    )

    with pytest.raises(OAuthFlowError, match="code verifier"):
        service.save_callback_credentials(
            "http://localhost:8000/oauth/callback?state=state&code=code",
            "state",
            "",
        )
