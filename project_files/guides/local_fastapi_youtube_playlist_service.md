# Local FastAPI YouTube Playlist Service

## Project structure

``` text
youtube_service/
├── app.py
├── client_secret.json
├── .env
└── .gitignore
```

## Install dependencies

``` bash
cd youtube_service
python3 -m venv .venv
source .venv/bin/activate

python3 -m pip install fastapi uvicorn google-api-python-client \
    google-auth google-auth-oauthlib google-auth-httplib2 \
    python-dotenv itsdangerous
```

## Create `.env`

Generate a secret:

``` bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Then create `.env`:

``` env
SESSION_SECRET=replace-this-with-the-generated-random-value
```

## Create `app.py`

``` python
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from starlette.middleware.sessions import SessionMiddleware

BASE_DIR = Path(__file__).resolve().parent
CLIENT_SECRET_FILE = BASE_DIR / "client_secret.json"
TOKEN_FILE = BASE_DIR / "token.json"

REDIRECT_URI = "http://localhost:8000/oauth/callback"
SCOPES = ["https://www.googleapis.com/auth/youtube.readonly"]

load_dotenv(BASE_DIR / ".env")
SESSION_SECRET = os.getenv("SESSION_SECRET")

if not SESSION_SECRET:
    raise RuntimeError("SESSION_SECRET is missing from .env")

app = FastAPI(title="Local YouTube Playlist Service")

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    same_site="lax",
    https_only=False,
)


def create_oauth_flow(state=None):
    return Flow.from_client_secrets_file(
        str(CLIENT_SECRET_FILE),
        scopes=SCOPES,
        state=state,
        redirect_uri=REDIRECT_URI,
    )


def save_credentials(credentials):
    TOKEN_FILE.write_text(credentials.to_json(), encoding="utf-8")
    try:
        TOKEN_FILE.chmod(0o600)
    except OSError:
        pass


def load_credentials():
    if not TOKEN_FILE.is_file():
        return None

    try:
        credentials = Credentials.from_authorized_user_file(
            str(TOKEN_FILE), SCOPES
        )
    except (ValueError, json.JSONDecodeError, OSError):
        return None

    if credentials.valid:
        return credentials

    if credentials.expired and credentials.refresh_token:
        try:
            credentials.refresh(GoogleAuthRequest())
            save_credentials(credentials)
            return credentials
        except RefreshError:
            return None

    return None


def get_youtube_service():
    credentials = load_credentials()

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Not authorized. Open http://localhost:8000/login first.",
        )

    return build(
        "youtube",
        "v3",
        credentials=credentials,
        cache_discovery=False,
    )


@app.get("/")
def home():
    return {
        "authorized": load_credentials() is not None,
        "login": "/login",
        "playlists": "/playlists",
    }


@app.get("/login")
def login(request: Request):
    flow = create_oauth_flow()

    authorization_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )

    request.session["oauth_state"] = state
    return RedirectResponse(authorization_url)


@app.get("/oauth/callback")
def oauth_callback(request: Request):
    stored_state = request.session.pop("oauth_state", None)
    returned_state = request.query_params.get("state")

    if not stored_state or returned_state != stored_state:
        raise HTTPException(
            status_code=400,
            detail="OAuth state is missing or does not match.",
        )

    flow = create_oauth_flow(state=stored_state)
    flow.fetch_token(authorization_response=str(request.url))
    save_credentials(flow.credentials)

    return RedirectResponse("/playlists")


@app.get("/playlists")
def list_playlists():
    youtube = get_youtube_service()
    playlists = []
    page_token = None

    while True:
        response = (
            youtube.playlists()
            .list(
                part="id,snippet,contentDetails,status",
                mine=True,
                maxResults=50,
                pageToken=page_token,
            )
            .execute()
        )

        for item in response.get("items", []):
            playlists.append(
                {
                    "id": item.get("id"),
                    "title": item.get("snippet", {}).get("title"),
                    "description": item.get("snippet", {}).get("description"),
                    "video_count": item.get("contentDetails", {}).get("itemCount"),
                    "privacy_status": item.get("status", {}).get("privacyStatus"),
                }
            )

        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return {"count": len(playlists), "playlists": playlists}


@app.get("/playlist-items")
def list_playlist_items(playlist_id: str):
    youtube = get_youtube_service()
    videos = []
    page_token = None

    while True:
        response = (
            youtube.playlistItems()
            .list(
                part="id,snippet,contentDetails,status",
                playlistId=playlist_id,
                maxResults=50,
                pageToken=page_token,
            )
            .execute()
        )

        for item in response.get("items", []):
            snippet = item.get("snippet", {})
            content = item.get("contentDetails", {})
            video_id = content.get("videoId")

            videos.append(
                {
                    "playlist_item_id": item.get("id"),
                    "video_id": video_id,
                    "title": snippet.get("title"),
                    "description": snippet.get("description"),
                    "position": snippet.get("position"),
                    "youtube_url": (
                        f"https://www.youtube.com/watch?v={video_id}"
                        if video_id else None
                    ),
                }
            )

        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return {
        "playlist_id": playlist_id,
        "count": len(videos),
        "videos": videos,
    }


@app.get("/logout")
def logout():
    TOKEN_FILE.unlink(missing_ok=True)
    return {"message": "Local token deleted. Open /login to authorize again."}
```

## Create `.gitignore`

``` gitignore
.venv/
__pycache__/
*.py[cod]

.env
client_secret.json
token.json
```

Do not commit `client_secret.json`, `token.json`, or `.env`.

## Run the service

``` bash
source .venv/bin/activate
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

Open:

``` text
http://localhost:8000/login
```

After you approve access, Google redirects to:

``` text
http://localhost:8000/oauth/callback
```

The application creates `token.json` automatically and redirects to:

``` text
http://localhost:8000/playlists
```

To list videos in one playlist:

``` text
http://localhost:8000/playlist-items?playlist_id=YOUR_PLAYLIST_ID
```

## Important hostname detail

Use `localhost`, not `127.0.0.1`, when starting the OAuth flow in your
browser, because your registered callback URI is:

``` text
http://localhost:8000/oauth/callback
```

The redirect URI used by the application must exactly match the
authorized redirect URI configured in Google Cloud.

## Credential files

  -----------------------------------------------------------------------
  File                    Purpose                 Source
  ----------------------- ----------------------- -----------------------
  `client_secret.json`    Identifies your OAuth   Downloaded from Google
                          application             Cloud

  `token.json`            Stores authorization    Created automatically
                          tokens for your account after successful
                                                  authorization

  `.env`                  Stores the local        Created locally
                          session signing secret  
  -----------------------------------------------------------------------

Because your OAuth app is in Testing mode, you may periodically need to
authorize again if the refresh token expires.
