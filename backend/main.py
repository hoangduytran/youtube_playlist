"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Optional
from urllib.parse import urlparse

import httpx
from fastapi import Depends, FastAPI, Header, Request
from fastapi import HTTPException
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from backend.config import Settings, get_settings
from backend.errors import AppError
from backend.debug_log import configure_logging, debug_log
from backend.models import (
    AuthStatus,
    PlaylistItemsRequest,
    PlaylistItemsResponse,
    PlaylistRequest,
    PlaylistSourceResponse,
    ServerSettings,
    TitleTranslationRequest,
    TitleTranslationResponse,
)
from backend.oauth_service import GoogleOAuthService, create_oauth_service
from backend.services import (
    PlaylistItemsService,
    PlaylistSourceRegistry,
    create_playlist_registry,
)
from backend.translation import TitleTranslationService, WebGoogleTranslateClient
from backend.youtube_client import ApiCredentials, HttpYouTubeApiClient


settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create shared clients and services for the app lifetime."""

    configure_logging()
    debug_log("Starting YouTube playlist review backend")
    timeout = httpx.Timeout(settings.http_timeout_seconds)
    async with httpx.AsyncClient(timeout=timeout) as http_client:
        youtube_client = HttpYouTubeApiClient(
            settings.youtube_api_base_url,
            settings.youtube_api_key,
            http_client,
        )
        app.state.playlist_registry = create_playlist_registry(youtube_client)
        app.state.playlist_items_service = PlaylistItemsService(youtube_client)
        app.state.oauth_service = create_oauth_service(settings)
        app.state.title_translation_service = TitleTranslationService(
            WebGoogleTranslateClient(http_client),
            settings.title_translation_cache_file,
        )
        yield
    debug_log("Stopped YouTube playlist review backend")


def get_session_secret(app_settings: Settings) -> str:
    """Return configured session secret or fail with setup guidance."""

    if app_settings.session_secret:
        return app_settings.session_secret
    raise RuntimeError("SESSION_SECRET is missing from .env")


def get_credentials(
    request: Request,
    x_youtube_api_key: Optional[str] = Header(default=None),
    x_youtube_access_token: Optional[str] = Header(default=None),
) -> ApiCredentials:
    """Build credentials from request headers and local OAuth storage."""

    api_key = x_youtube_api_key.strip() if x_youtube_api_key else None
    access_token = x_youtube_access_token.strip() if x_youtube_access_token else None
    if access_token is None:
        access_token = get_oauth_service(request).get_access_token()
    return ApiCredentials(api_key=api_key, access_token=access_token)


def get_playlist_registry(request: Request) -> PlaylistSourceRegistry:
    """Return the app playlist registry."""

    return request.app.state.playlist_registry


def get_playlist_items_service(request: Request) -> PlaylistItemsService:
    """Return the app playlist item service."""

    return request.app.state.playlist_items_service


def get_oauth_service(request: Request) -> GoogleOAuthService:
    """Return the app OAuth service."""

    return request.app.state.oauth_service


def get_title_translation_service(request: Request) -> TitleTranslationService:
    """Return the app title translation service."""

    return request.app.state.title_translation_service


app = FastAPI(title="YouTube Playlist Review", lifespan=lifespan)
app.add_middleware(
    SessionMiddleware,
    secret_key=get_session_secret(settings),
    same_site="lax",
    https_only=False,
)
app.mount("/statics", StaticFiles(directory=settings.statics_dir), name="statics")


@app.middleware("http")
async def redirect_to_oauth_host(request: Request, call_next):
    """Keep browser cookies on the same host used by OAuth redirect URI."""

    if should_redirect_to_oauth_host(request, settings):
        return RedirectResponse(
            build_oauth_host_url(request, settings),
            status_code=307,
        )
    return await call_next(request)


@app.middleware("http")
async def revalidate_frontend_files(request: Request, call_next):
    """Make browsers revalidate the UI so edited app.js/styles.css are never stale."""

    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/statics/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    """Return application errors with a consistent response shape."""

    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": {"message": exc.message, "code": exc.code}},
    )


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    """Serve the frontend entry point."""

    return FileResponse(static_file("index.html"))


@app.get("/api/health")
async def health() -> dict:
    """Return a tiny health check payload."""

    return {"ok": True}


@app.get("/api/auth/status", response_model=AuthStatus)
async def auth_status(
    oauth_service: GoogleOAuthService = Depends(get_oauth_service),
) -> AuthStatus:
    """Return current local OAuth status."""

    return AuthStatus(
        authorized=oauth_service.is_authorized(),
        has_client_secret=settings.has_client_secret,
        has_session_secret=settings.has_session_secret,
    )


@app.get("/login", include_in_schema=False)
async def login(
    request: Request,
    oauth_service: GoogleOAuthService = Depends(get_oauth_service),
) -> RedirectResponse:
    """Start the server-side Google OAuth flow."""

    authorization_request = oauth_service.create_authorization_request()
    request.session["oauth_state"] = authorization_request.state
    request.session["oauth_code_verifier"] = authorization_request.code_verifier
    return RedirectResponse(authorization_request.authorization_url)


@app.get("/oauth/callback", include_in_schema=False)
async def oauth_callback(
    request: Request,
    oauth_service: GoogleOAuthService = Depends(get_oauth_service),
) -> RedirectResponse:
    """Handle Google's OAuth callback and store credentials locally."""

    stored_state = request.session.get("oauth_state")
    returned_state = request.query_params.get("state")
    if not stored_state or returned_state != stored_state:
        debug_log(
            "OAuth callback state mismatch "
            f"(stored={'present' if stored_state else 'missing'}, "
            f"returned={'present' if returned_state else 'missing'})"
        )
        if request.session.pop("oauth_retried", False):
            raise HTTPException(
                status_code=400,
                detail=(
                    "OAuth state is missing or does not match. "
                    "Open /login in a fresh tab and complete sign-in once."
                ),
            )
        # A stale or replayed callback (old tab, Back, reload): restart once.
        request.session["oauth_retried"] = True
        return RedirectResponse("/login")
    request.session.pop("oauth_state", None)
    request.session.pop("oauth_retried", None)
    code_verifier = request.session.pop("oauth_code_verifier", "")
    oauth_service.save_callback_credentials(
        str(request.url),
        stored_state,
        code_verifier,
    )
    return RedirectResponse("/")


@app.get("/logout", include_in_schema=False)
async def logout(
    request: Request,
    oauth_service: GoogleOAuthService = Depends(get_oauth_service),
) -> RedirectResponse:
    """Clear local OAuth credentials and browser session state."""

    request.session.clear()
    oauth_service.clear_credentials()
    return RedirectResponse("/")


@app.get("/api/settings", response_model=ServerSettings)
async def server_settings() -> ServerSettings:
    """Return settings safe for browser use."""

    return ServerSettings(
        has_api_key=settings.has_api_key,
        has_client_secret=settings.has_client_secret,
        has_session_secret=settings.has_session_secret,
        oauth_redirect_uri=settings.oauth_redirect_uri,
    )


@app.post("/api/playlists", response_model=PlaylistSourceResponse)
async def load_playlists(
    payload: PlaylistRequest,
    credentials: ApiCredentials = Depends(get_credentials),
    registry: PlaylistSourceRegistry = Depends(get_playlist_registry),
) -> PlaylistSourceResponse:
    """Load playlists from a public channel, account, or direct playlist."""

    return await registry.load(payload, credentials)


@app.post("/api/playlist-items", response_model=PlaylistItemsResponse)
async def load_playlist_items(
    payload: PlaylistItemsRequest,
    credentials: ApiCredentials = Depends(get_credentials),
    service: PlaylistItemsService = Depends(get_playlist_items_service),
) -> PlaylistItemsResponse:
    """Load one page of videos from a playlist."""

    return await service.load_page(payload, credentials)


@app.post("/api/translate-titles", response_model=TitleTranslationResponse)
async def translate_titles(
    payload: TitleTranslationRequest,
    service: TitleTranslationService = Depends(get_title_translation_service),
) -> TitleTranslationResponse:
    """Translate video titles to English or Vietnamese (cached on disk)."""

    result = await service.translate_titles_detailed(payload.titles, payload.target)
    return TitleTranslationResponse(
        target=payload.target,
        translations=result.translations,
        pending=result.pending,
        retry_after_seconds=result.retry_after_seconds,
    )


def static_file(name: str) -> Path:
    """Return a path inside the frontend UI directory."""

    return settings.ui_dir / name


def should_redirect_to_oauth_host(request: Request, app_settings: Settings) -> bool:
    """Return whether a browser request should use the OAuth callback host."""

    redirect_uri = urlparse(app_settings.oauth_redirect_uri)
    request_host = request.url.hostname
    is_safe_method = request.method in {"GET", "HEAD"}
    is_browser_entry = request.url.path in {"/", "/login"}
    return bool(
        is_safe_method
        and is_browser_entry
        and redirect_uri.hostname
        and request_host
        and request_host != redirect_uri.hostname
    )


def build_oauth_host_url(request: Request, app_settings: Settings) -> str:
    """Build the current request URL with the OAuth callback host and port."""

    redirect_uri = urlparse(app_settings.oauth_redirect_uri)
    port = redirect_uri.port or request.url.port
    netloc = redirect_uri.hostname or request.url.netloc
    if port:
        netloc = f"{netloc}:{port}"
    return str(request.url.replace(scheme=redirect_uri.scheme or "http", netloc=netloc))
