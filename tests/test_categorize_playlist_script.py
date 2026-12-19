"""Tests for the cooking categorisation command helpers."""

import pytest

from backend.categorization import TranslationResult, VideoMetadata, categorize_video
from backend.errors import AppError
from scripts.categorize_playlist import (
    build_markdown_listing,
    collect_translation_required,
    display_title,
    ensure_translations_completed,
    format_csv_row,
    group_assignments_by_category,
    resolve_playlist_id,
)


def test_reports_use_translated_english_title_as_display_title() -> None:
    video = VideoMetadata(
        video_id="VID1",
        title="红烧牛肉面",
        url="https://www.youtube.com/watch?v=VID1",
    )
    assignment = categorize_video(
        video,
        TranslationResult(title="Chinese braised beef noodle soup"),
    )

    row = format_csv_row(assignment)
    markdown = build_markdown_listing(group_assignments_by_category([assignment]))

    assert display_title(assignment) == "Chinese braised beef noodle soup"
    assert row["display_title"] == "Chinese braised beef noodle soup"
    assert "[Chinese braised beef noodle soup]" in markdown
    assert "original: 红烧牛肉面" in markdown


def test_apply_blocks_untranslated_chinese_or_vietnamese_items() -> None:
    assignment = categorize_video(VideoMetadata(video_id="VID1", title="Bún bò Huế"))

    with pytest.raises(AppError, match="need English translation"):
        ensure_translations_completed([assignment])


def test_markdown_lists_items_that_still_need_translation() -> None:
    assignment = categorize_video(VideoMetadata(video_id="VID1", title="Bún bò Huế"))

    markdown = build_markdown_listing(
        group_assignments_by_category([assignment]),
        collect_translation_required([assignment]),
    )

    assert "## Needs English Translation" in markdown
    assert "Bún bò Huế" in markdown


def test_resolve_playlist_id_rejects_placeholder() -> None:
    with pytest.raises(AppError, match="Replace PLAYLIST_URL_OR_ID"):
        resolve_playlist_id("PLAYLIST_URL_OR_ID")
