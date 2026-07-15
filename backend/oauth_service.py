"""Server-side Google OAuth flow and token storage."""

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import urlparse

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from oauthlib.oauth2 import OAuth2Error

from backend.config import Settings
from backend.errors import CredentialsError, OAuthFlowError
from backend.debug_log import debug_log, warning_log


@dataclass(frozen=True)
class AuthorizationRequest:
    """OAuth authorization URL plus callback validation values."""

    authorization_url: str
    state: str
    code_verifier: str


class CredentialStore:
    """Persist and refresh OAuth credentials from a local token file."""

    def __init__(self, token_file: Path, scopes: Tuple[str, ...]) -> None:
        self.token_file = token_file
        self.scopes = scopes

    def load_credentials(self) -> Optional[Credentials]:
        """Load valid credentials, refreshing them when possible."""

        credentials = self.read_credentials()
        if credentials is None:
            return None
        if credentials.valid:
            return credentials
        if credentials.expired and credentials.refresh_token:
            return self.refresh_credentials(credentials)
        return None

    def read_credentials(self) -> Optional[Credentials]:
        """Read credentials from disk."""

        if not self.token_file.is_file():
            return None
        try:
            return Credentials.from_authorized_user_file(
                str(self.token_file),
                self.scopes,
            )
        except (ValueError, json.JSONDecodeError, OSError) as exc:
            debug_log("Ignoring unreadable OAuth token file: %s", exc)
            return None

    def refresh_credentials(self, credentials: Credentials) -> Optional[Credentials]:
        """Refresh expired credentials and persist the new token."""

        try:
            credentials.refresh(GoogleAuthRequest())
        except RefreshError as exc:
            debug_log("OAuth token refresh failed: %s", exc)
            return None
        self.save_credentials(credentials)
        return credentials

    def save_credentials(self, credentials: Credentials) -> None:
        """Write credentials to disk with user-only permissions where possible."""

        self.token_file.parent.mkdir(parents=True, exist_ok=True)
        self.token_file.write_text(credentials.to_json(), encoding="utf-8")
        try:
            self.token_file.chmod(0o600)
        except OSError as exc:
            debug_log("Could not chmod OAuth token file: %s", exc)

    def clear_credentials(self) -> None:
        """Remove stored credentials."""

        try:
            self.token_file.unlink()
        except FileNotFoundError:
            return


class GoogleOAuthService:
    """Create OAuth flows and expose the current access token."""

    def __init__(self, settings: Settings, credential_store: CredentialStore) -> None:
        self.settings = settings
        self.credential_store = credential_store

    def is_authorized(self) -> bool:
        """Return whether stored credentials are currently usable."""

        return self.credential_store.load_credentials() is not None

    def get_access_token(self) -> Optional[str]:
        """Return a valid OAuth access token when one is stored."""

        credentials = self.credential_store.load_credentials()
        if credentials is None:
            return None
        return credentials.token

    def create_authorization_request(self) -> AuthorizationRequest:
        """Create a Google authorization URL and anti-CSRF state value."""

        flow = self.create_flow()
        authorization_url, state = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        return AuthorizationRequest(
            authorization_url=authorization_url,
            state=state,
            code_verifier=flow.code_verifier or "",
        )

    def save_callback_credentials(
        self,
        authorization_response: str,
        state: str,
        code_verifier: str,
    ) -> None:
        """Exchange an OAuth callback URL for credentials and save them."""

        if not code_verifier:
            raise OAuthFlowError(
                "OAuth session is missing a code verifier. Open /login and try again."
            )
        allow_local_insecure_transport(self.settings.oauth_redirect_uri)
        flow = self.create_flow(state=state, code_verifier=code_verifier)
        try:
            flow.fetch_token(authorization_response=authorization_response)
        except OAuth2Error as exc:
            message = describe_oauth_error(exc)
            warning_log("OAuth callback failed: %s", message)
            raise OAuthFlowError(
                f"Google OAuth callback could not be completed: {message}. Open /login and try again."
            ) from exc
        self.credential_store.save_credentials(flow.credentials)

    def clear_credentials(self) -> None:
        """Clear stored OAuth credentials."""

        self.credential_store.clear_credentials()

    def create_flow(
        self,
        state: Optional[str] = None,
        code_verifier: Optional[str] = None,
    ) -> Flow:
        """Create a Google OAuth flow from the local client secret file."""

        self.ensure_oauth_ready()
        return Flow.from_client_secrets_file(
            str(self.settings.client_secret_file),
            scopes=list(self.settings.oauth_scopes),
            state=state,
            redirect_uri=self.settings.oauth_redirect_uri,
            code_verifier=code_verifier,
        )

    def ensure_oauth_ready(self) -> None:
        """Validate local OAuth configuration before starting a flow."""

        if not self.settings.has_client_secret:
            raise CredentialsError("Missing auth/client_secret.json.")


def create_oauth_service(settings: Settings) -> GoogleOAuthService:
    """Create the OAuth service and backing credential store."""

    credential_store = CredentialStore(settings.token_file, settings.oauth_scopes)
    return GoogleOAuthService(settings, credential_store)


def allow_local_insecure_transport(redirect_uri: str) -> None:
    """Allow OAuth over HTTP only for localhost development callbacks."""

    parsed = urlparse(redirect_uri)
    if parsed.scheme == "http" and is_local_host(parsed.hostname):
        os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")


def is_local_host(hostname: Optional[str]) -> bool:
    """Return whether a hostname is local development only."""

    return hostname in {"localhost", "127.0.0.1", "::1"}


def describe_oauth_error(exc: OAuth2Error) -> str:
    """Return a safe, concise OAuth error message."""

    parts = [
        str(part)
        for part in (
            getattr(exc, "error", None),
            getattr(exc, "description", None),
        )
        if part
    ]
    if parts:
        return " - ".join(dict.fromkeys(parts))
    return exc.__class__.__name__
