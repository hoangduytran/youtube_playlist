"""Categorise a cooking YouTube playlist into tag-like playlists."""

from __future__ import annotations

import argparse
import asyncio
import csv
import os
from pathlib import Path
from typing import Iterable, Optional, Sequence, Tuple

import httpx

from backend.categorization import (
    CategorizationStatus,
    CategorizedVideo,
    TranslationResult,
    VideoMetadata,
    build_original_text,
    categorize_video,
    detect_language_tags,
)
from backend.config import Settings, get_settings
from backend.debug_log import configure_logging, error_log, info_log, warning_log
from backend.errors import AppError, CredentialsError
from backend.models import PlaylistItemsRequest, VideoSummary
from backend.oauth_service import create_oauth_service
from backend.playlist_writer import CategoryPlaylistWriter, PlaylistWriteResult
from backend.services import PlaylistItemsService
from backend.translation import GoogleTranslateClient
from backend.utils import extract_playlist_id
from backend.youtube_client import ApiCredentials, HttpYouTubeApiClient


DESCRIPTION_TRANSLATION_LIMIT = 800
DEFAULT_REPORT_DIR = Path("reports")
REPORT_COLUMNS = (
    "position",
    "video_id",
    "status",
    "language_tags",
    "original_title",
    "english_title",
    "display_title",
    "channel_title",
    "categories",
    "url",
)
WRITE_SCOPES = frozenset(
    (
        "https://www.googleapis.com/auth/youtube",
        "https://www.googleapis.com/auth/youtube.force-ssl",
    )
)
PLAYLIST_PLACEHOLDERS = frozenset(("PLAYLIST_URL_OR_ID", "playlist_url_or_id"))


def main() -> None:
    """Run the categorisation CLI."""

    configure_logging()
    args = parse_args()
    try:
        asyncio.run(run(args))
    except AppError as exc:
        error_log("%s", exc.message)
        raise SystemExit(1) from exc


async def run(args: argparse.Namespace) -> None:
    """Coordinate playlist loading, categorisation, reporting, and writes."""

    settings = get_settings()
    playlist_id = resolve_playlist_id(args.playlist)
    report_path = resolve_report_path(args.output, playlist_id, "csv")
    markdown_path = resolve_report_path(args.markdown_output, playlist_id, "md")
    async with build_http_client(settings) as http_client:
        youtube_client = build_youtube_client(settings, http_client)
        credentials = load_credentials(settings, require_access_token=args.apply)
        warn_if_write_scope_missing(args.apply, settings)
        videos = await load_all_videos(youtube_client, playlist_id, credentials, args.limit)
        translator = build_translator(args, http_client)
        assignments = await categorize_videos(videos, translator)
        write_csv_report(report_path, assignments)
        write_markdown_listing(markdown_path, assignments)
        result = await apply_if_requested(args, youtube_client, credentials, assignments)
    log_completion(report_path, markdown_path, assignments, result)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--playlist", required=True, help="Cooking playlist URL or ID.")
    parser.add_argument("--output", help="CSV report path.")
    parser.add_argument("--markdown-output", help="English Markdown listing path.")
    parser.add_argument("--translate-api-key", help="Google Translation API key.")
    parser.add_argument("--apply", action="store_true", help="Create/add category playlists.")
    parser.add_argument("--limit", type=int, default=0, help="Limit videos for a trial run.")
    parser.add_argument(
        "--privacy-status",
        default="private",
        choices=("private", "unlisted", "public"),
        help="Privacy for new category playlists.",
    )
    return parser.parse_args()


def resolve_playlist_id(raw_playlist: str) -> str:
    """Return a playlist ID from a URL or raw input."""

    if raw_playlist.strip() in PLAYLIST_PLACEHOLDERS:
        raise AppError("Replace PLAYLIST_URL_OR_ID with your real playlist URL or ID.")
    playlist_id = extract_playlist_id(raw_playlist)
    if not playlist_id:
        raise AppError("Enter a valid YouTube playlist URL or ID.")
    return playlist_id


def resolve_report_path(raw_path: Optional[str], playlist_id: str, suffix: str) -> Path:
    """Resolve an explicit or default report path."""

    if raw_path:
        return Path(raw_path)
    return DEFAULT_REPORT_DIR / f"cooking_categories_{playlist_id}.{suffix}"


def build_http_client(settings: Settings) -> httpx.AsyncClient:
    """Create the shared async HTTP client."""

    timeout = httpx.Timeout(settings.http_timeout_seconds)
    return httpx.AsyncClient(timeout=timeout)


def build_youtube_client(
    settings: Settings,
    http_client: httpx.AsyncClient,
) -> HttpYouTubeApiClient:
    """Create the YouTube API client."""

    return HttpYouTubeApiClient(
        settings.youtube_api_base_url,
        settings.youtube_api_key,
        http_client,
    )


def load_credentials(
    settings: Settings,
    require_access_token: bool,
) -> ApiCredentials:
    """Load API key and stored OAuth access token."""

    oauth_service = create_oauth_service(settings)
    access_token = oauth_service.get_access_token()
    if require_access_token and not access_token:
        raise CredentialsError("Connect Google before running with --apply.")
    return ApiCredentials(api_key=settings.youtube_api_key, access_token=access_token)


def warn_if_write_scope_missing(is_apply: bool, settings: Settings) -> None:
    """Log OAuth setup guidance when write scopes are not configured."""

    has_write_scope = bool(set(settings.oauth_scopes) & WRITE_SCOPES)
    if is_apply and not has_write_scope:
        warning_log(
            "YOUTUBE_OAUTH_SCOPES does not include a write scope; "
            "set it to https://www.googleapis.com/auth/youtube and reconnect."
        )


async def load_all_videos(
    youtube_client: HttpYouTubeApiClient,
    playlist_id: str,
    credentials: ApiCredentials,
    limit: int,
) -> Tuple[VideoSummary, ...]:
    """Load every video from the source playlist."""

    service = PlaylistItemsService(youtube_client)
    page_token = ""
    items = []
    while True:
        response = await service.load_page(
            PlaylistItemsRequest(playlist_id=playlist_id, page_token=page_token),
            credentials,
        )
        items.extend(response.items)
        if limit and len(items) >= limit:
            return tuple(items[:limit])
        page_token = response.next_page_token
        if not page_token:
            return tuple(items)


def build_translator(
    args: argparse.Namespace,
    http_client: httpx.AsyncClient,
) -> Optional[GoogleTranslateClient]:
    """Create a translator when a Translation API key is available."""

    api_key = resolve_translate_api_key(args.translate_api_key)
    if not api_key:
        return None
    return GoogleTranslateClient(api_key=api_key, http_client=http_client)


def resolve_translate_api_key(raw_key: Optional[str]) -> str:
    """Return the configured Translation API key."""

    candidates = (
        raw_key or "",
        os.getenv("GOOGLE_TRANSLATE_API_KEY", ""),
        os.getenv("YOUTUBE_API_KEY", ""),
    )
    return next((candidate.strip() for candidate in candidates if candidate.strip()), "")


async def categorize_videos(
    videos: Sequence[VideoSummary],
    translator: Optional[GoogleTranslateClient],
) -> Tuple[CategorizedVideo, ...]:
    """Translate where needed and categorise every video."""

    assignments = []
    for item in videos:
        video = video_summary_to_metadata(item)
        translation = await translate_if_required(video, translator)
        assignments.append(categorize_video(video, translation))
    return tuple(assignments)


def video_summary_to_metadata(item: VideoSummary) -> VideoMetadata:
    """Convert API response DTOs to categorisation metadata."""

    return VideoMetadata(
        video_id=item.video_id,
        title=item.title,
        description=item.description,
        channel_title=item.channel_title,
        position=item.position,
        url=item.url,
    )


async def translate_if_required(
    video: VideoMetadata,
    translator: Optional[GoogleTranslateClient],
) -> Optional[TranslationResult]:
    """Translate Chinese/Vietnamese metadata before categorisation."""

    language_tags = detect_language_tags(build_original_text(video))
    if not language_tags or translator is None:
        return None
    title, description = await translator.translate_texts(
        (video.title, trim_description(video.description))
    )
    return TranslationResult(title=title, description=description)


def trim_description(description: str) -> str:
    """Limit translated descriptions to keep API usage predictable."""

    return description[:DESCRIPTION_TRANSLATION_LIMIT]


def write_csv_report(path: Path, assignments: Iterable[CategorizedVideo]) -> None:
    """Write the reviewable CSV categorisation report."""

    ensure_parent_dir(path)
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=REPORT_COLUMNS)
        writer.writeheader()
        writer.writerows(format_csv_row(assignment) for assignment in assignments)


def format_csv_row(assignment: CategorizedVideo) -> dict:
    """Convert an assignment to one CSV row."""

    return {
        "position": assignment.video.position,
        "video_id": assignment.video.video_id,
        "status": assignment.status.value,
        "language_tags": "; ".join(sorted(assignment.language_tags)),
        "original_title": assignment.video.title,
        "english_title": assignment.translated_title,
        "display_title": display_title(assignment),
        "channel_title": assignment.video.channel_title,
        "categories": "; ".join(category.playlist_title for category in assignment.categories),
        "url": assignment.video.url,
    }


def write_markdown_listing(path: Path, assignments: Iterable[CategorizedVideo]) -> None:
    """Write an English category listing for translated items."""

    ensure_parent_dir(path)
    assignment_tuple = tuple(assignments)
    grouped = group_assignments_by_category(assignment_tuple)
    translation_required = collect_translation_required(assignment_tuple)
    path.write_text(
        build_markdown_listing(grouped, translation_required),
        encoding="utf-8",
    )


def group_assignments_by_category(
    assignments: Iterable[CategorizedVideo],
) -> dict[str, list[CategorizedVideo]]:
    """Group assignments under category playlist titles."""

    grouped: dict[str, list[CategorizedVideo]] = {}
    for assignment in assignments:
        for category in assignment.categories:
            grouped.setdefault(category.playlist_title, []).append(assignment)
    return grouped


def build_markdown_listing(
    grouped: dict[str, list[CategorizedVideo]],
    translation_required: Iterable[CategorizedVideo] = (),
) -> str:
    """Build a Markdown listing using English display titles."""

    lines = ["# Cooking Category Listing", ""]
    for category_title in sorted(grouped):
        lines.extend((f"## {category_title}", ""))
        lines.extend(format_markdown_item(item) for item in grouped[category_title])
        lines.append("")
    translation_required_list = tuple(translation_required)
    if translation_required_list:
        lines.extend(("## Needs English Translation", ""))
        lines.extend(format_markdown_item(item) for item in translation_required_list)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def format_markdown_item(assignment: CategorizedVideo) -> str:
    """Format one video for the Markdown listing."""

    title = display_title(assignment)
    suffix = translation_note(assignment)
    return f"- [{title}]({assignment.video.url}){suffix}"


def display_title(assignment: CategorizedVideo) -> str:
    """Return the English title when translated, otherwise original title."""

    return assignment.translated_title or assignment.video.title


def translation_note(assignment: CategorizedVideo) -> str:
    """Return a note when the displayed title came from translation."""

    if assignment.translated_title:
        return f" _(original: {assignment.video.title})_"
    return ""


def collect_translation_required(
    assignments: Iterable[CategorizedVideo],
) -> Tuple[CategorizedVideo, ...]:
    """Return videos that still need English translation."""

    return tuple(
        assignment
        for assignment in assignments
        if assignment.status == CategorizationStatus.TRANSLATION_REQUIRED
    )


async def apply_if_requested(
    args: argparse.Namespace,
    youtube_client: HttpYouTubeApiClient,
    credentials: ApiCredentials,
    assignments: Iterable[CategorizedVideo],
) -> Optional[PlaylistWriteResult]:
    """Apply assignments to YouTube when requested."""

    assignment_tuple = tuple(assignments)
    if not args.apply:
        return None
    ensure_translations_completed(assignment_tuple)
    writer = CategoryPlaylistWriter(youtube_client)
    return await writer.apply_assignments(
        assignment_tuple,
        credentials,
        privacy_status=args.privacy_status,
    )


def ensure_translations_completed(assignments: Iterable[CategorizedVideo]) -> None:
    """Block writes when required translations are still missing."""

    missing_count = sum(
        1
        for assignment in assignments
        if assignment.status == CategorizationStatus.TRANSLATION_REQUIRED
    )
    if missing_count:
        raise AppError(
            f"{missing_count} item(s) need English translation before --apply. "
            "Set GOOGLE_TRANSLATE_API_KEY or pass --translate-api-key."
        )


def ensure_parent_dir(path: Path) -> None:
    """Create the report parent directory when needed."""

    path.parent.mkdir(parents=True, exist_ok=True)


def log_completion(
    report_path: Path,
    markdown_path: Path,
    assignments: Iterable[CategorizedVideo],
    result: Optional[PlaylistWriteResult],
) -> None:
    """Log a concise command summary."""

    assignment_tuple = tuple(assignments)
    translation_count = count_translation_required(assignment_tuple)
    info_log("Wrote CSV report: %s", report_path)
    info_log("Wrote English listing: %s", markdown_path)
    info_log("Categorised %s video(s)", len(assignment_tuple))
    if translation_count:
        warning_log("%s video(s) still require English translation", translation_count)
    if result is not None:
        log_write_result(result)


def count_translation_required(assignments: Iterable[CategorizedVideo]) -> int:
    """Count videos awaiting translation."""

    return sum(
        1
        for assignment in assignments
        if assignment.status == CategorizationStatus.TRANSLATION_REQUIRED
    )


def log_write_result(result: PlaylistWriteResult) -> None:
    """Log YouTube mutation counts."""

    info_log(
        "Applied playlists: %s created, %s reused, %s items added, %s already present",
        result.created_playlists,
        result.reused_playlists,
        result.added_items,
        result.skipped_existing_items,
    )


if __name__ == "__main__":
    main()
