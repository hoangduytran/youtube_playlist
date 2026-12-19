"""Cooking playlist categorisation rules."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re
from typing import FrozenSet, Iterable, Tuple


CJK_PATTERN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
SEARCH_SEPARATOR_PATTERN = re.compile(r"[^a-z0-9]+")
VIETNAMESE_MARKS = frozenset(
    "àáảãạăắằẳẵặâấầẩẫậ"
    "èéẻẽẹêếềểễệ"
    "ìíỉĩị"
    "òóỏõọôốồổỗộơớờởỡợ"
    "ùúủũụưứừửữự"
    "ỳýỷỹỵđ"
    "ÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬ"
    "ÈÉẺẼẸÊẾỀỂỄỆ"
    "ÌÍỈĨỊ"
    "ÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢ"
    "ÙÚỦŨỤƯỨỪỬỮỰ"
    "ỲÝỶỸỴĐ"
)


class CategorizationStatus(str, Enum):
    """State of one categorisation decision."""

    CATEGORIZED = "categorized"
    TRANSLATION_REQUIRED = "translation_required"


@dataclass(frozen=True)
class CategoryDefinition:
    """A playlist category and the text signals that assign videos to it."""

    slug: str
    playlist_title: str
    keywords: Tuple[str, ...]
    language_tags: Tuple[str, ...] = ()


@dataclass(frozen=True)
class VideoMetadata:
    """Text and identifiers needed to categorise a playlist item."""

    video_id: str
    title: str
    description: str = ""
    channel_title: str = ""
    position: int = 0
    url: str = ""


@dataclass(frozen=True)
class TranslationResult:
    """English text translated from source playlist metadata."""

    title: str = ""
    description: str = ""


@dataclass(frozen=True)
class CategorizedVideo:
    """Categorisation result for one video."""

    video: VideoMetadata
    translated_title: str
    translated_description: str
    language_tags: FrozenSet[str]
    status: CategorizationStatus
    categories: Tuple[CategoryDefinition, ...]


OTHER_CATEGORY = CategoryDefinition(
    slug="other",
    playlist_title="Cooking - Other",
    keywords=(),
)


DEFAULT_CATEGORY_DEFINITIONS: Tuple[CategoryDefinition, ...] = (
    CategoryDefinition(
        "cuisine-chinese",
        "Cooking - Cuisine - Chinese",
        (
            "chinese",
            "cantonese",
            "sichuan",
            "szechuan",
            "hong kong",
            "shanghai",
            "beijing",
            "dim sum",
            "wonton",
            "bao",
            "char siu",
            "mapo",
            "lo mein",
            "chow mein",
        ),
        ("chinese",),
    ),
    CategoryDefinition(
        "cuisine-vietnamese",
        "Cooking - Cuisine - Vietnamese",
        (
            "vietnamese",
            "viet",
            "pho",
            "banh mi",
            "bun bo",
            "bun cha",
            "goi cuon",
            "nuoc cham",
            "com tam",
            "banh xeo",
        ),
        ("vietnamese",),
    ),
    CategoryDefinition(
        "cuisine-thai",
        "Cooking - Cuisine - Thai",
        ("thai", "pad thai", "tom yum", "som tam", "green curry", "red curry"),
    ),
    CategoryDefinition(
        "cuisine-korean",
        "Cooking - Cuisine - Korean",
        ("korean", "kimchi", "bulgogi", "bibimbap", "gochujang", "tteokbokki"),
    ),
    CategoryDefinition(
        "cuisine-japanese",
        "Cooking - Cuisine - Japanese",
        ("japanese", "ramen", "sushi", "udon", "soba", "teriyaki", "tempura"),
    ),
    CategoryDefinition(
        "cuisine-indian",
        "Cooking - Cuisine - Indian",
        ("indian", "masala", "biryani", "tandoori", "dal", "naan", "paneer"),
    ),
    CategoryDefinition(
        "dish-soup",
        "Cooking - Dish - Soups",
        ("soup", "broth", "stew", "pho", "ramen", "tom yum", "hot pot"),
    ),
    CategoryDefinition(
        "dish-noodles",
        "Cooking - Dish - Noodles",
        (
            "noodle",
            "noodles",
            "pho",
            "ramen",
            "udon",
            "soba",
            "lo mein",
            "chow mein",
            "pad thai",
            "spaghetti",
            "pasta",
        ),
    ),
    CategoryDefinition(
        "dish-rice",
        "Cooking - Dish - Rice",
        ("rice", "fried rice", "risotto", "biryani", "congee", "com tam"),
    ),
    CategoryDefinition(
        "dish-dumplings",
        "Cooking - Dish - Dumplings",
        ("dumpling", "dumplings", "wonton", "gyoza", "mandu", "bao", "siu mai"),
    ),
    CategoryDefinition(
        "dish-curry",
        "Cooking - Dish - Curry",
        ("curry", "masala", "korma", "vindaloo", "green curry", "red curry"),
    ),
    CategoryDefinition(
        "dish-dessert",
        "Cooking - Dish - Desserts",
        ("dessert", "cake", "cookie", "pudding", "sweet", "ice cream", "che"),
    ),
    CategoryDefinition(
        "dish-baking",
        "Cooking - Dish - Baking",
        ("bake", "baking", "bread", "cake", "cookie", "pastry", "oven"),
    ),
    CategoryDefinition(
        "dish-sauce",
        "Cooking - Dish - Sauces",
        ("sauce", "dip", "dipping", "marinade", "gravy", "nuoc cham", "chutney"),
    ),
    CategoryDefinition(
        "ingredient-chicken",
        "Cooking - Ingredient - Chicken",
        ("chicken", "wings", "drumstick", "thigh", "breast"),
    ),
    CategoryDefinition(
        "ingredient-beef",
        "Cooking - Ingredient - Beef",
        ("beef", "steak", "brisket", "oxtail", "short rib"),
    ),
    CategoryDefinition(
        "ingredient-pork",
        "Cooking - Ingredient - Pork",
        ("pork", "bacon", "ham", "char siu", "belly", "ribs"),
    ),
    CategoryDefinition(
        "ingredient-seafood",
        "Cooking - Ingredient - Seafood",
        ("seafood", "fish", "shrimp", "prawn", "crab", "salmon", "squid"),
    ),
    CategoryDefinition(
        "ingredient-vegetarian",
        "Cooking - Ingredient - Vegetarian",
        ("vegetarian", "vegan", "tofu", "mushroom", "vegetable", "plant based"),
    ),
    CategoryDefinition(
        "technique-stir-fry",
        "Cooking - Technique - Stir Fry",
        ("stir fry", "stir fried", "wok", "saute"),
    ),
    CategoryDefinition(
        "technique-grilling",
        "Cooking - Technique - Grilling",
        ("grill", "grilled", "barbecue", "bbq", "smoked", "charcoal"),
    ),
    CategoryDefinition(
        "technique-fermentation",
        "Cooking - Technique - Fermentation",
        ("ferment", "fermented", "pickle", "pickled", "kimchi", "sourdough"),
    ),
    CategoryDefinition(
        "meal-quick",
        "Cooking - Meal - Quick Meals",
        ("quick", "easy", "15 minute", "20 minute", "30 minute", "weeknight"),
    ),
)


def categorize_video(
    video: VideoMetadata,
    translation: TranslationResult | None = None,
    definitions: Iterable[CategoryDefinition] = DEFAULT_CATEGORY_DEFINITIONS,
) -> CategorizedVideo:
    """Return category assignments for one cooking video."""

    original_text = build_original_text(video)
    language_tags = detect_language_tags(original_text)
    if language_tags and not has_translation(translation):
        return CategorizedVideo(
            video=video,
            translated_title="",
            translated_description="",
            language_tags=language_tags,
            status=CategorizationStatus.TRANSLATION_REQUIRED,
            categories=(),
        )
    classification_text = build_classification_text(video, translation)
    categories = match_categories(classification_text, language_tags, definitions)
    return CategorizedVideo(
        video=video,
        translated_title=translation.title if translation else "",
        translated_description=translation.description if translation else "",
        language_tags=language_tags,
        status=CategorizationStatus.CATEGORIZED,
        categories=categories or (OTHER_CATEGORY,),
    )


def build_original_text(video: VideoMetadata) -> str:
    """Combine source metadata used for language detection."""

    return " ".join((video.title, video.description, video.channel_title)).strip()


def detect_language_tags(text: str) -> FrozenSet[str]:
    """Detect source-language hints that require English translation."""

    tags = []
    if CJK_PATTERN.search(text):
        tags.append("chinese")
    if any(character in VIETNAMESE_MARKS for character in text):
        tags.append("vietnamese")
    return frozenset(tags)


def has_translation(translation: TranslationResult | None) -> bool:
    """Return whether translated text is available for categorisation."""

    return bool(translation and (translation.title or translation.description))


def build_classification_text(
    video: VideoMetadata,
    translation: TranslationResult | None,
) -> str:
    """Build the English-ish text used by keyword rules."""

    if has_translation(translation):
        translated = translation or TranslationResult()
        return " ".join(
            (translated.title, translated.description, video.channel_title)
        ).strip()
    return build_original_text(video)


def match_categories(
    text: str,
    language_tags: FrozenSet[str],
    definitions: Iterable[CategoryDefinition],
) -> Tuple[CategoryDefinition, ...]:
    """Return every category whose language or keyword signals match."""

    search_text = normalize_search_text(text)
    matches = [
        definition
        for definition in definitions
        if category_matches(definition, search_text, language_tags)
    ]
    return tuple(matches)


def category_matches(
    definition: CategoryDefinition,
    search_text: str,
    language_tags: FrozenSet[str],
) -> bool:
    """Return whether one definition matches the candidate text."""

    has_language_match = bool(set(definition.language_tags) & language_tags)
    has_keyword_match = any(
        keyword_matches(search_text, keyword)
        for keyword in definition.keywords
    )
    return has_language_match or has_keyword_match


def normalize_search_text(text: str) -> str:
    """Normalize arbitrary text for whole-keyword matching."""

    lowered = text.lower()
    collapsed = SEARCH_SEPARATOR_PATTERN.sub(" ", lowered)
    return f" {collapsed.strip()} "


def keyword_matches(search_text: str, keyword: str) -> bool:
    """Return whether the normalized keyword appears in normalized text."""

    normalized_keyword = normalize_search_text(keyword).strip()
    if not normalized_keyword:
        return False
    return f" {normalized_keyword} " in search_text

