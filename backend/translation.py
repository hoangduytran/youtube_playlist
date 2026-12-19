"""Translation helpers for playlist metadata."""

from __future__ import annotations

import asyncio
import json
import re
import time
import unicodedata
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import urlencode

import httpx

from backend.debug_log import debug_log, info_log
from backend.errors import AppError


GOOGLE_TRANSLATE_URL = "https://translation.googleapis.com/language/translate/v2"
GOOGLE_WEB_TRANSLATE_URL = "https://translate.googleapis.com/translate_a/single"
GOOGLE_DICT_TRANSLATE_URL = "https://clients5.google.com/translate_a/t"
FORM_HEADERS = {"Content-Type": "application/x-www-form-urlencoded"}
RATE_LIMIT_BASE_SECONDS = 120.0
RATE_LIMIT_MAX_SECONDS = 1800.0


class TranslationError(AppError):
    """Raised when metadata translation cannot be completed."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=502, code="translation_error")


class RateLimitedError(TranslationError):
    """Raised when Google answers 429; carries whatever was translated before it."""

    def __init__(
        self,
        message: str,
        partial: Optional[Mapping[int, str]] = None,
        retry_after: float = 0.0,
    ) -> None:
        super().__init__(message)
        self.status_code = 429
        self.code = "translation_rate_limited"
        self.partial: Dict[int, str] = dict(partial or {})
        self.retry_after = retry_after


@dataclass(frozen=True)
class GoogleTranslateClient:
    """Google Cloud Translation API v2 client."""

    api_key: str
    http_client: httpx.AsyncClient
    translate_url: str = GOOGLE_TRANSLATE_URL

    async def translate_texts(
        self,
        texts: Sequence[str],
        target_language: str = "en",
    ) -> Tuple[str, ...]:
        """Translate text values and preserve blank positions."""

        non_blank_texts = [text for text in texts if text.strip()]
        if not non_blank_texts:
            return tuple("" for _ in texts)
        translated = await self.fetch_translations(non_blank_texts, target_language)
        return rebuild_translation_positions(texts, translated)

    async def fetch_translations(
        self,
        texts: Sequence[str],
        target_language: str,
    ) -> Tuple[str, ...]:
        """Call Google Translate and return translated text values."""

        try:
            response = await self.http_client.post(
                self.translate_url,
                params={"key": self.api_key},
                json={"q": list(texts), "target": target_language, "format": "text"},
            )
        except httpx.HTTPError as exc:
            raise TranslationError(str(exc)) from exc
        data = parse_translation_response(response)
        if response.status_code >= 400:
            raise TranslationError(extract_translation_error(data, response))
        translations = extract_translations(data)
        if len(translations) != len(texts):
            raise TranslationError("Google Translation returned an unexpected result count.")
        return translations


SUPPORTED_TITLE_LANGUAGES = ("en", "vi")


def needs_translation(text: str, target_language: str = "en") -> bool:
    """Return whether a title should be sent for translation into target_language.

    English: only titles with non-ASCII letters (CJK, Vietnamese, Cyrillic, ...).
    Other targets: any title with letters; the endpoint auto-detects the source
    and returns already-target-language text unchanged.
    """

    if target_language == "en":
        return any(character.isalpha() and not character.isascii() for character in text)
    return any(character.isalpha() for character in text)


BATCH_SEPARATOR = "\n\n\n\n"
BATCH_MAX_CHARS = 3500
BATCH_MAX_ITEMS = 50
BATCH_MARKER_PATTERN = re.compile(r"(?:^|\n+)\s*\[(\d+)\]\s*\n")
VIETNAMESE_ONLY_LETTERS = frozenset("ăâđêôơưĂÂĐÊÔƠƯ")
SCRIPT_PREFIXES = (
    ("HIRAGANA", "ja"),
    ("KATAKANA", "ja"),
    ("HANGUL", "ko"),
    ("CJK", "han"),
    ("CYRILLIC", "cyrillic"),
    ("THAI", "thai"),
    ("ARABIC", "arabic"),
    ("HEBREW", "hebrew"),
    ("DEVANAGARI", "devanagari"),
    ("GREEK", "greek"),
)


def script_group(text: str) -> str:
    """Bucket a title by writing system so each batch has one source language.

    The web endpoint detects one language per request (sl=auto); mixing scripts
    in one batch leaves the minority lines untranslated.
    """

    found = set()
    for character in text:
        if character.isascii() or not character.isalpha():
            continue
        if character in VIETNAMESE_ONLY_LETTERS:
            found.add("vi")
            continue
        name = unicodedata.name(character, "")
        for prefix, group in SCRIPT_PREFIXES:
            if name.startswith(prefix):
                found.add(group)
                break
        else:
            found.add("vi" if "WITH" in name and _is_vietnamese_mark(character) else "latin")
    for group in ("ja", "ko", "han", "cyrillic", "thai", "arabic", "hebrew", "devanagari", "greek", "vi", "latin"):
        if group in found:
            return group
    return "ascii"


def _is_vietnamese_mark(character: str) -> bool:
    """Vietnamese tone marks: dot below, hook above, and tilde on vowels."""

    decomposed = unicodedata.normalize("NFD", character)
    return any(mark in decomposed for mark in ("\u0323", "\u0309"))


def build_batches(
    indexed_texts: Sequence[Tuple[int, str]],
    max_items: int = BATCH_MAX_ITEMS,
    max_chars: int = BATCH_MAX_CHARS,
) -> list:
    """Split (index, text) pairs into batches bounded by item count and size."""

    batches, current, size = [], [], 0
    for index, text in indexed_texts:
        cost = len(text) + 12
        if current and (len(current) >= max_items or size + cost > max_chars):
            batches.append(current)
            current, size = [], 0
        current.append((index, text))
        size += cost
    if current:
        batches.append(current)
    return batches


def encode_batch(batch: Sequence[Tuple[int, str]]) -> str:
    """Join texts as "[n]\\n<text>" blocks; newlines inside a title become spaces."""

    return BATCH_SEPARATOR.join(
        f"[{position}]\n{' '.join(text.split())}"
        for position, (_, text) in enumerate(batch)
    )


def decode_batch(translated: str, batch_size: int) -> Dict[int, str]:
    """Map batch positions back to translated text; unknown or missing markers are dropped."""

    parts = BATCH_MARKER_PATTERN.split(translated)
    result: Dict[int, str] = {}
    for marker, value in zip(parts[1::2], parts[2::2]):
        position = int(marker)
        if 0 <= position < batch_size and value.strip():
            result[position] = " ".join(value.split())
    return result


def clean_title(text: str) -> str:
    """Collapse whitespace and newlines inside a title."""

    return " ".join(text.split())


@dataclass(frozen=True)
class DictChromeClient:
    """Keyless batch client for clients5.google.com (client=dict-chrome-ex).

    One POST carries many q= values; the reply is a list in the same order,
    and the source language is detected per title, so mixed scripts are fine.
    """

    http_client: httpx.AsyncClient
    translate_url: str = GOOGLE_DICT_TRANSLATE_URL
    max_items: int = 100
    max_chars: int = 8000

    async def translate_texts(
        self,
        texts: Sequence[str],
        target_language: str = "en",
    ) -> Tuple[str, ...]:
        """Translate in sequential batches; raise RateLimitedError with partial results on 429."""

        results: Dict[int, str] = {}
        indexed = [(index, clean_title(text)) for index, text in enumerate(texts) if text.strip()]
        for batch in build_batches(indexed, self.max_items, self.max_chars):
            await self.run_batch(batch, target_language, results)
        # Google occasionally leaves some items of a batch blank: re-send just
        # those once (still batched) before the caller falls back to gtx.
        blanks = [(index, text) for index, text in indexed if index not in results]
        if blanks and len(blanks) < len(indexed):
            info_log(f"clients5 left {len(blanks)} title(s) blank; retrying them once as a batch")
            for batch in build_batches(blanks, self.max_items, self.max_chars):
                await self.run_batch(batch, target_language, results)
        return tuple(results.get(index, "") for index in range(len(texts)))

    async def run_batch(
        self,
        batch: Sequence[Tuple[int, str]],
        target_language: str,
        results: Dict[int, str],
    ) -> None:
        """Translate one batch into results; on 429 re-raise with what is done so far."""

        try:
            values = await self.fetch([text for _, text in batch], target_language)
        except RateLimitedError as exc:
            raise RateLimitedError(str(exc), partial=results) from exc
        for (index, _), value in zip(batch, values):
            if value:
                results[index] = value

    async def fetch(self, texts: Sequence[str], target_language: str) -> Tuple[str, ...]:
        """POST one batch and return translations aligned with texts."""

        info_log(f"Translate request: clients5 batch of {len(texts)} title(s) -> {target_language}")
        try:
            response = await self.http_client.post(
                self.translate_url,
                params={"client": "dict-chrome-ex", "sl": "auto", "tl": target_language},
                content=urlencode([("q", text) for text in texts]),
                headers=FORM_HEADERS,
            )
        except httpx.HTTPError as exc:
            raise TranslationError(str(exc)) from exc
        raise_for_translate_status(response, "clients5")
        try:
            data = response.json()
        except ValueError as exc:
            raise TranslationError("clients5 translate returned invalid JSON.") from exc
        return parse_dict_translations(data, len(texts))


def parse_dict_translations(data: Any, expected: int) -> Tuple[str, ...]:
    """Parse [[text, lang], ...] (or [text, ...]) aligned with the request order."""

    if not isinstance(data, list) or len(data) != expected:
        raise TranslationError(
            f"clients5 translate returned {len(data) if isinstance(data, list) else 'no'} "
            f"result(s) for {expected} title(s)."
        )
    values = []
    for item in data:
        if isinstance(item, list) and item and isinstance(item[0], str):
            values.append(clean_title(unescape(item[0])))
        elif isinstance(item, str):
            values.append(clean_title(unescape(item)))
        else:
            values.append("")
    blank = [item for item, value in zip(data, values) if not value]
    if blank:
        info_log(f"clients5 returned {len(blank)} blank item(s); sample: {json.dumps(blank[0], ensure_ascii=False)[:200]}")
    return tuple(values)


def raise_for_translate_status(response: httpx.Response, backend: str) -> None:
    """Raise RateLimitedError on 429 and TranslationError on other HTTP errors."""

    if response.status_code == 429:
        raise RateLimitedError(f"Google {backend} translate returned 429 Too Many Requests")
    if response.status_code >= 400:
        raise TranslationError(
            f"Google {backend} translate returned {response.status_code} {response.reason_phrase}"
        )


class WebGoogleTranslateClient:
    """Keyless title translator: clients5 batches first, gtx batches as fallback.

    A backend that answers 429 is skipped for a back-off period (2 min, doubling
    to 30 min) so a rate limit is not prolonged by more requests. Both endpoints
    are unofficial and can change without notice.
    """

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        backends: Optional[Sequence[Any]] = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.backends = tuple(backends) if backends is not None else (
            DictChromeClient(http_client),
            GtxBatchClient(http_client),
        )
        self.clock = clock
        self._blocked_until: Dict[int, float] = {}
        self._strikes: Dict[int, int] = {}

    def retry_after(self) -> float:
        """Seconds until the earliest blocked backend may be tried again (0 if any is free)."""

        now = self.clock()
        waits = [self._blocked_until.get(index, 0.0) - now for index in range(len(self.backends))]
        return max(0.0, min(waits)) if waits else 0.0

    def block(self, index: int) -> None:
        """Back off a backend after a 429."""

        strikes = self._strikes.get(index, 0) + 1
        self._strikes[index] = strikes
        delay = min(RATE_LIMIT_BASE_SECONDS * 2 ** (strikes - 1), RATE_LIMIT_MAX_SECONDS)
        self._blocked_until[index] = self.clock() + delay
        debug_log(f"Translation backend {type(self.backends[index]).__name__} rate-limited; pausing {delay:.0f}s")

    async def translate_texts(
        self,
        texts: Sequence[str],
        target_language: str = "en",
    ) -> Tuple[str, ...]:
        """Translate texts; raise RateLimitedError (with partial results) if every backend is blocked."""

        results: Dict[int, str] = {}
        remaining = [index for index, text in enumerate(texts) if text.strip()]
        last_error: Optional[TranslationError] = None
        rate_limited = False
        for backend_index, backend in enumerate(self.backends):
            if not remaining:
                break
            if self.clock() < self._blocked_until.get(backend_index, 0.0):
                rate_limited = True
                continue
            subset = [texts[index] for index in remaining]
            try:
                values: Sequence[str] = await backend.translate_texts(subset, target_language)
                self._strikes[backend_index] = 0
            except RateLimitedError as exc:
                self.block(backend_index)
                rate_limited = True
                last_error = exc
                values = [exc.partial.get(position, "") for position in range(len(subset))]
            except TranslationError as exc:
                debug_log(f"Translation backend {type(backend).__name__} failed: {exc}")
                last_error = exc
                values = [""] * len(subset)
            for index, value in zip(remaining, values):
                if value:
                    results[index] = value
            remaining = [index for index in remaining if index not in results]
        if remaining and rate_limited and self.retry_after() > 0:
            raise RateLimitedError(
                "Google translate is rate-limiting requests.",
                partial=results,
                retry_after=self.retry_after(),
            )
        if remaining and not results and last_error is not None:
            raise last_error
        return tuple(results.get(index, "") for index in range(len(texts)))


@dataclass(frozen=True)
class GtxBatchClient:
    """Keyless client for translate.googleapis.com (client=gtx), used as fallback.

    Titles are grouped by script and sent in batches ("[n]" marker per title,
    blank lines between); anything a batch misses is retried one by one.
    """

    http_client: httpx.AsyncClient
    translate_url: str = GOOGLE_WEB_TRANSLATE_URL
    max_concurrency: int = 4

    async def translate_texts(
        self,
        texts: Sequence[str],
        target_language: str = "en",
    ) -> Tuple[str, ...]:
        """Translate each text, returning "" for blanks and failed items."""

        semaphore = asyncio.Semaphore(self.max_concurrency)
        results: Dict[int, str] = {}
        errors: list = []
        groups: Dict[str, list] = {}
        for index, text in enumerate(texts):
            if text.strip():
                groups.setdefault(script_group(text), []).append((index, text))

        async def run_batch(batch: Sequence[Tuple[int, str]]) -> None:
            try:
                async with semaphore:
                    translated, detected = await self.fetch(encode_batch(batch), target_language)
            except TranslationError as exc:
                errors.append(exc)
                return
            decoded = decode_batch(translated, len(batch))
            for position, (index, text) in enumerate(batch):
                value = decoded.get(position, "")
                unchanged = value.strip().lower() == " ".join(text.split()).lower()
                if value and not (unchanged and detected != target_language):
                    results[index] = value

        batches = [batch for group in groups.values() for batch in build_batches(group)]
        await asyncio.gather(*(run_batch(batch) for batch in batches))

        retry = [
            (index, text)
            for group in groups.values()
            for index, text in group
            if index not in results
        ]
        hit_rate_limit = any(isinstance(error, RateLimitedError) for error in errors)
        if retry and not hit_rate_limit and len(errors) < len(batches):
            await self.retry_individually(retry, target_language, semaphore, results, errors)

        if any(isinstance(error, RateLimitedError) for error in errors):
            raise RateLimitedError(str(errors[0]), partial=results)
        wanted = sum(len(group) for group in groups.values())
        if wanted and not results and errors:
            raise errors[0]
        for error in errors:
            debug_log(f"Title translation failed: {error}")
        return tuple(results.get(index, "") for index in range(len(texts)))

    async def retry_individually(
        self,
        items: Sequence[Tuple[int, str]],
        target_language: str,
        semaphore: asyncio.Semaphore,
        results: Dict[int, str],
        errors: list,
    ) -> None:
        """Translate titles a batch missed (or left unchanged) one request each."""

        async def run_one(index: int, text: str) -> None:
            try:
                async with semaphore:
                    value, _ = await self.fetch(" ".join(text.split()), target_language)
            except TranslationError as exc:
                errors.append(exc)
                return
            if value:
                results[index] = value

        await asyncio.gather(*(run_one(index, text) for index, text in items))

    async def fetch_translation(self, text: str, target_language: str) -> str:
        """Translate one text."""

        value, _ = await self.fetch(text, target_language)
        return value

    async def fetch(self, text: str, target_language: str) -> Tuple[str, str]:
        """POST one query; return (translated text, detected source language)."""

        count = len(BATCH_MARKER_PATTERN.findall(text)) or 1
        info_log(f"Translate request: gtx {'batch' if count > 1 else 'single'} of {count} title(s) -> {target_language}")
        try:
            response = await self.http_client.post(
                self.translate_url,
                params={"client": "gtx", "sl": "auto", "tl": target_language, "dt": "t"},
                data={"q": text},
            )
        except httpx.HTTPError as exc:
            raise TranslationError(str(exc)) from exc
        raise_for_translate_status(response, "gtx")
        try:
            data = response.json()
        except ValueError as exc:
            raise TranslationError("Google web translate returned invalid JSON.") from exc
        return parse_web_translation(data), parse_detected_language(data)


def parse_web_translation(data: Any) -> str:
    """Join translated segments from a client=gtx response: [[[text, src, ...], ...], ...]."""

    if not isinstance(data, list) or not data or not isinstance(data[0], list):
        raise TranslationError("Google web translate returned an unexpected payload.")
    return "".join(
        str(segment[0])
        for segment in data[0]
        if isinstance(segment, list) and segment and isinstance(segment[0], str)
    ).strip()


def parse_detected_language(data: Any) -> str:
    """Return the source language gtx detected (third element), or ""."""

    if isinstance(data, list) and len(data) > 2 and isinstance(data[2], str):
        return data[2]
    return ""


@dataclass(frozen=True)
class TitleTranslationResult:
    """Translations plus what is still outstanding."""

    translations: Dict[str, str]
    pending: List[str]
    retry_after_seconds: float = 0.0


class TitleTranslationService:
    """Translate titles with a persistent JSON cache: {target_language: {original: translated}}."""

    def __init__(self, client: WebGoogleTranslateClient, cache_file: Path) -> None:
        self.client = client
        self.cache_file = cache_file
        self._cache: Optional[Dict[str, Dict[str, str]]] = None
        # (language, title) -> future resolved when an in-progress request finishes.
        # Concurrent callers wait only for the titles they share, never for a whole
        # unrelated batch, so the visible page is not queued behind background work.
        self._inflight: Dict[Tuple[str, str], asyncio.Future] = {}

    async def translate_titles(
        self,
        titles: Iterable[str],
        target_language: str = "en",
    ) -> Dict[str, str]:
        """Return {original: translated} for titles that need translation."""

        return (await self.translate_titles_detailed(titles, target_language)).translations

    async def translate_titles_detailed(
        self,
        titles: Iterable[str],
        target_language: str = "en",
    ) -> TitleTranslationResult:
        """Translate titles; on a rate limit return cached/partial results and when to retry."""

        if target_language not in SUPPORTED_TITLE_LANGUAGES:
            raise TranslationError(f"Unsupported title language: {target_language}")
        wanted = list(dict.fromkeys(
            title for title in titles if needs_translation(title, target_language)
        ))
        if not wanted:
            return TitleTranslationResult(translations={}, pending=[])
        retry_after = 0.0
        cache = self.load_cache()
        language_cache = cache.setdefault(target_language, {})
        missing = [title for title in wanted if title not in language_cache]
        shared = {
            self._inflight[(target_language, title)]
            for title in missing
            if (target_language, title) in self._inflight
        }
        own = [title for title in missing if (target_language, title) not in self._inflight]
        if own:
            done = asyncio.get_running_loop().create_future()
            for title in own:
                self._inflight[(target_language, title)] = done
            try:
                try:
                    translated = await self.client.translate_texts(own, target_language)
                except RateLimitedError as exc:
                    retry_after = exc.retry_after or RATE_LIMIT_BASE_SECONDS
                    translated = tuple(exc.partial.get(index, "") for index in range(len(own)))
                new_entries = {
                    title: value
                    for title, value in zip(own, translated)
                    if value
                }
                if new_entries:
                    language_cache.update(new_entries)
                    self.save_cache(cache)
            finally:
                for title in own:
                    self._inflight.pop((target_language, title), None)
                done.set_result(None)
        if shared:
            await asyncio.gather(*shared)
        return TitleTranslationResult(
            translations={title: language_cache[title] for title in wanted if title in language_cache},
            # Only a rate limit makes titles "pending" (retry after the hint). Other
            # failures are not pending, so clients do not re-request them in a loop.
            pending=(
                [title for title in wanted if title not in language_cache]
                if retry_after > 0
                else []
            ),
            retry_after_seconds=round(retry_after, 1),
        )

    def load_cache(self) -> Dict[str, Dict[str, str]]:
        """Load the cache file once; a missing or corrupt file starts empty."""

        if self._cache is None:
            try:
                raw = json.loads(self.cache_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raw = {}
            self._cache = {
                str(language): {str(key): str(value) for key, value in entries.items()}
                for language, entries in (raw.items() if isinstance(raw, dict) else [])
                if isinstance(entries, dict)
            }
        return self._cache

    def save_cache(self, cache: Mapping[str, Mapping[str, str]]) -> None:
        """Write the cache atomically."""

        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        temp_file = self.cache_file.with_suffix(".tmp")
        temp_file.write_text(
            json.dumps(cache, ensure_ascii=False, indent=0, sort_keys=True),
            encoding="utf-8",
        )
        temp_file.replace(self.cache_file)


def rebuild_translation_positions(
    original_texts: Sequence[str],
    translated_texts: Sequence[str],
) -> Tuple[str, ...]:
    """Reinsert blank translation slots to match the original request."""

    translated_iter = iter(translated_texts)
    values = [
        next(translated_iter) if text.strip() else ""
        for text in original_texts
    ]
    return tuple(values)


def parse_translation_response(response: httpx.Response) -> Mapping[str, Any]:
    """Decode a Google Translation response body."""

    try:
        data = response.json()
    except ValueError:
        return {}
    return data if isinstance(data, Mapping) else {}


def extract_translation_error(
    data: Mapping[str, Any],
    response: httpx.Response,
) -> str:
    """Return a concise Translation API error message."""

    error = data.get("error")
    if isinstance(error, Mapping):
        return str(error.get("message") or response.reason_phrase)
    return response.reason_phrase


def extract_translations(data: Mapping[str, Any]) -> Tuple[str, ...]:
    """Extract translated strings from a Google Translation payload."""

    translations = as_mapping(data.get("data")).get("translations", [])
    if not isinstance(translations, list):
        raise TranslationError("Google Translation response did not include translations.")
    return tuple(
        unescape(str(item.get("translatedText") or ""))
        for item in translations
        if isinstance(item, Mapping)
    )


def as_mapping(value: Any) -> Mapping[str, Any]:
    """Return mapping values safely at API boundaries."""

    return value if isinstance(value, Mapping) else {}
