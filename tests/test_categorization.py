"""Tests for cooking playlist categorisation rules."""

from backend.categorization import (
    CategorizationStatus,
    TranslationResult,
    VideoMetadata,
    categorize_video,
    detect_language_tags,
)


def test_chinese_text_requires_translation_before_categorizing() -> None:
    video = VideoMetadata(video_id="VID1", title="红烧牛肉面")

    assignment = categorize_video(video)

    assert assignment.status == CategorizationStatus.TRANSLATION_REQUIRED
    assert assignment.categories == ()
    assert assignment.language_tags == frozenset({"chinese"})


def test_chinese_text_uses_english_translation_for_categories() -> None:
    video = VideoMetadata(video_id="VID1", title="红烧牛肉面")
    translation = TranslationResult(title="Chinese braised beef noodle soup")

    assignment = categorize_video(video, translation)

    titles = [category.playlist_title for category in assignment.categories]
    assert assignment.status == CategorizationStatus.CATEGORIZED
    assert "Cooking - Cuisine - Chinese" in titles
    assert "Cooking - Ingredient - Beef" in titles
    assert "Cooking - Dish - Noodles" in titles


def test_vietnamese_text_requires_translation_before_categorizing() -> None:
    video = VideoMetadata(video_id="VID2", title="Bún bò Huế")

    assignment = categorize_video(video)

    assert assignment.status == CategorizationStatus.TRANSLATION_REQUIRED
    assert assignment.categories == ()
    assert assignment.language_tags == frozenset({"vietnamese"})


def test_vietnamese_text_uses_english_translation_for_categories() -> None:
    video = VideoMetadata(video_id="VID2", title="Bún bò Huế")
    translation = TranslationResult(title="Vietnamese spicy beef noodle soup")

    assignment = categorize_video(video, translation)

    titles = [category.playlist_title for category in assignment.categories]
    assert "Cooking - Cuisine - Vietnamese" in titles
    assert "Cooking - Ingredient - Beef" in titles
    assert "Cooking - Dish - Noodles" in titles


def test_english_cooking_text_categorizes_without_translation() -> None:
    video = VideoMetadata(video_id="VID3", title="Quick chicken fried rice")

    assignment = categorize_video(video)

    titles = [category.playlist_title for category in assignment.categories]
    assert assignment.status == CategorizationStatus.CATEGORIZED
    assert "Cooking - Ingredient - Chicken" in titles
    assert "Cooking - Dish - Rice" in titles
    assert "Cooking - Meal - Quick Meals" in titles


def test_unknown_english_text_goes_to_other_category() -> None:
    video = VideoMetadata(video_id="VID4", title="Kitchen notes")

    assignment = categorize_video(video)

    assert [category.playlist_title for category in assignment.categories] == [
        "Cooking - Other"
    ]


def test_detect_language_tags_can_find_both_languages() -> None:
    tags = detect_language_tags("Cách làm 红烧肉")

    assert tags == frozenset({"chinese", "vietnamese"})

