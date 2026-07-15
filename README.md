# YouTube Playlist Review

FastAPI-backed web app for reviewing long YouTube playlists with thumbnails, paging, links, local reviewed checkboxes, and CSV export.

## Layout

```text
backend/           FastAPI app, API client, providers, services
frontend/ui/       HTML entry point
frontend/statics/  CSS and browser JavaScript
tests/             Backend unit tests
```

## Run

```bash
$PYENV/bin/python3 -m pip install -r requirements.txt
$PYENV/bin/python3 -c "import secrets; print(secrets.token_urlsafe(32))"
$PYENV/bin/python3 -m uvicorn backend.main:app --port 8000
```

Open `http://localhost:8000`.

You can also leave `YOUTUBE_API_KEY` unset and enter an API key in the left panel. The frontend sends that key only to the local FastAPI backend.
For live reload during development, add `--reload`.

Create a local `.env` before starting the server:

```env
SESSION_SECRET=replace-this-with-the-generated-random-value
OAUTH_REDIRECT_URI=http://localhost:8000/oauth/callback
```

## Credentials

Create credentials in Google Cloud:

1. Enable **YouTube Data API v3**.
2. Create an **API key** for public channel and playlist access.
3. Create an **OAuth Web application client** for private or account-owned playlists.
4. Put the downloaded file at `auth/client_secret.json`.
5. For OAuth, add `http://localhost:8000/oauth/callback` to **Authorized redirect URIs**.

OAuth starts at `/login`, returns through `/oauth/callback`, and stores refreshed local credentials in ignored `auth/token.json`.

## Architecture

- `YouTubeApiClient` is the backend API boundary.
- `GoogleOAuthService` owns the local OAuth flow and token storage.
- `PlaylistSource` is the polymorphic source contract.
- `ChannelPlaylistSource`, `MinePlaylistSource`, and `DirectPlaylistSource` specialize playlist loading without route-level source branching.
- `PlaylistItemsService` handles long playlist paging through `playlistItems.list`.

## What it can load

- Public playlists for `https://www.youtube.com/@willhdq`.
- Playlists owned by the signed-in account through OAuth.
- A direct playlist URL or playlist ID.

YouTube returns playlists and playlist items in pages of up to 50 records, so the app keeps fetching pages in the background and lets you page through the table while it loads.

## Notes

The YouTube Data API exposes public channel playlists and playlists owned by the authenticated user. If YouTube does not expose a saved playlist collection through the API for your account, paste individual saved playlist URLs into the **Playlist** source.

References:

- https://developers.google.com/youtube/v3/docs/channels/list
- https://developers.google.com/youtube/v3/docs/playlists/list
- https://developers.google.com/youtube/v3/docs/playlistItems/list
- https://developers.google.com/youtube/v3/guides/auth/client-side-web-apps
