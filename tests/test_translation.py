"""Tests for keyless title translation and its disk cache."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest

from urllib.parse import parse_qs

from backend.translation import (
    DictChromeClient,
    GtxBatchClient,
    RateLimitedError,
    TitleTranslationService,
    TranslationError,
    WebGoogleTranslateClient,
    decode_batch,
    encode_batch,
    needs_translation,
    parse_web_translation,
    script_group,
)


def form_q(request: httpx.Request) -> str:
    return parse_qs(request.content.decode())["q"][0]


def batch_titles(query: str) -> list:
    """Titles inside an encoded batch (or the single title)."""

    if not query.startswith("[0]"):
        return [query]
    decoded = decode_batch(query, 1000)
    return [decoded[i] for i in sorted(decoded)]


def echo_batch(query: str, fn) -> str:
    titles = batch_titles(query)
    if not query.startswith("[0]"):
        return fn(titles[0])
    return encode_batch([(i, fn(t)) for i, t in enumerate(titles)])


def gtx_payload(*segments: str, detected: str = "zh-CN") -> list:
    return [[[segment, "src", None, None] for segment in segments], None, detected]


def make_client(handler) -> WebGoogleTranslateClient:
    """Translator using only the gtx fallback backend (gtx-format mock handlers)."""

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return WebGoogleTranslateClient(http_client, backends=(GtxBatchClient(http_client),))


def form_qs(request: httpx.Request) -> list:
    return parse_qs(request.content.decode()).get("q", [])


def test_needs_translation_flags_non_ascii_letters_only() -> None:
    assert needs_translation("红烧肉做法")
    assert needs_translation("Cách làm phở bò")
    assert needs_translation("Борщ")
    assert not needs_translation("Easy Braised Pork 🔥 #1")
    assert not needs_translation("")
    assert needs_translation("Easy Braised Pork", "vi")
    assert not needs_translation("123 🔥", "vi")


def test_parse_web_translation_joins_segments() -> None:
    assert parse_web_translation(gtx_payload("Braised pork. ", "Easy recipe")) == (
        "Braised pork. Easy recipe"
    )
    with pytest.raises(TranslationError):
        parse_web_translation({"error": "nope"})


def test_service_translates_once_and_persists_cache(tmp_path: Path) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        query = form_q(request)
        calls.extend(batch_titles(query))
        assert request.url.params["client"] == "gtx"
        assert request.url.params["tl"] == "en"
        return httpx.Response(200, json=gtx_payload(echo_batch(query, lambda t: f"EN:{t}")))

    cache_file = tmp_path / "cache" / "titles.json"
    service = TitleTranslationService(make_client(handler), cache_file)

    first = asyncio.run(service.translate_titles(["红烧肉", "English title", "红烧肉"]))
    second = asyncio.run(service.translate_titles(["红烧肉"]))

    assert first == {"红烧肉": "EN:红烧肉"}
    assert second == first
    assert calls == ["红烧肉"]
    assert json.loads(cache_file.read_text(encoding="utf-8")) == {"en": {"红烧肉": "EN:红烧肉"}}

    reloaded = TitleTranslationService(make_client(handler), cache_file)
    assert asyncio.run(reloaded.translate_titles(["红烧肉"])) == first
    assert calls == ["红烧肉"]


def test_service_returns_pending_titles_and_retry_hint_when_rate_limited(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        query = form_q(request)
        if "坏" in query:
            return httpx.Response(429)
        return httpx.Response(200, json=gtx_payload(echo_batch(query, lambda t: "good")))

    service = TitleTranslationService(make_client(handler), tmp_path / "titles.json")

    assert asyncio.run(service.translate_titles(["好"])) == {"好": "good"}
    result = asyncio.run(service.translate_titles_detailed(["好", "坏"]))
    assert result.translations == {"好": "good"}
    assert result.pending == ["坏"]
    assert result.retry_after_seconds == 120


def test_service_caches_each_target_language_separately(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        tl = request.url.params["tl"]
        query = form_q(request)
        return httpx.Response(200, json=gtx_payload(echo_batch(query, lambda t: f"{tl}:{t}"), detected="x"))

    service = TitleTranslationService(make_client(handler), tmp_path / "titles.json")

    english = asyncio.run(service.translate_titles(["红烧肉", "Pasta"], "en"))
    vietnamese = asyncio.run(service.translate_titles(["红烧肉", "Pasta"], "vi"))

    assert english == {"红烧肉": "en:红烧肉"}
    assert vietnamese == {"红烧肉": "vi:红烧肉", "Pasta": "vi:Pasta"}
    with pytest.raises(TranslationError, match="Unsupported"):
        asyncio.run(service.translate_titles(["红烧肉"], "fr"))


def test_concurrent_calls_share_inflight_titles_without_waiting_on_others(tmp_path: Path) -> None:
    calls = []
    slow_release = asyncio.Event()

    async def run() -> tuple:
        async def handler(request: httpx.Request) -> httpx.Response:
            query = form_q(request)
            calls.extend(batch_titles(query))
            if "慢" in query:
                await slow_release.wait()
            return httpx.Response(200, json=gtx_payload(echo_batch(query, lambda t: f"EN:{t}")))

        service = TitleTranslationService(make_client(handler), tmp_path / "titles.json")

        background = asyncio.create_task(service.translate_titles(["慢", "共"]))
        await asyncio.sleep(0)
        visible = await asyncio.wait_for(service.translate_titles(["快"]), timeout=1)
        shared = asyncio.create_task(service.translate_titles(["共"]))
        slow_release.set()
        return visible, await background, await shared

    visible, background, shared = asyncio.run(run())

    assert visible == {"快": "EN:快"}
    assert background == {"慢": "EN:慢", "共": "EN:共"}
    assert shared == {"共": "EN:共"}
    assert sorted(calls) == sorted(["慢", "共", "快"])


def test_script_group_buckets_titles_by_writing_system() -> None:
    assert script_group("家常红烧肉") == "han"
    assert script_group("ラーメンの作り方") == "ja"
    assert script_group("김치찌개") == "ko"
    assert script_group("Cách làm phở bò") == "vi"
    assert script_group("Борщ") == "cyrillic"
    assert script_group("Crème brûlée") == "latin"
    assert script_group("Simple pasta") == "ascii"


def test_batch_round_trip_maps_translations_back_by_marker() -> None:
    batch = [(7, "红烧肉"), (2, "鸡蛋\n饼"), (9, "面条")]
    encoded = encode_batch(batch)
    assert encoded == "[0]\n红烧肉\n\n\n\n[1]\n鸡蛋 饼\n\n\n\n[2]\n面条"
    reply = "[0]\nBraised pork\n\n\n\n[2]\n Noodles \n"
    assert decode_batch(reply, 3) == {0: "Braised pork", 2: "Noodles"}


def test_client_batches_per_script_and_retries_missed_titles() -> None:
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        query = form_q(request)
        requests.append(query)
        if query.startswith("[0]"):
            titles = batch_titles(query)
            # Simulate gtx dropping the second marker of a batch.
            reply = "\n\n\n\n".join(f"[{i}]\nEN:{t}" for i, t in enumerate(titles) if i != 1)
            return httpx.Response(200, json=gtx_payload(reply))
        return httpx.Response(200, json=gtx_payload(f"EN1:{query}"))

    client = make_client(handler)
    texts = ["红烧肉", "鸡蛋饼", "Борщ", "", "面条"]
    result = asyncio.run(client.translate_texts(texts, "en"))

    assert result == ("EN:红烧肉", "EN1:鸡蛋饼", "EN:Борщ", "", "EN:面条")
    batched = [q for q in requests if q.startswith("[0]")]
    assert sorted(batch_titles(q)[0] for q in batched) == ["Борщ", "红烧肉"]
    assert "鸡蛋饼" in requests


def test_client_retries_lines_left_untranslated_by_wrong_detection() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        query = form_q(request)
        if query.startswith("[0]"):
            # Batch detected as Chinese: the latin-group line comes back unchanged.
            return httpx.Response(200, json=gtx_payload(query, detected="fr"))
        return httpx.Response(200, json=gtx_payload("Burnt cream", detected="fr"))

    result = asyncio.run(make_client(handler).translate_texts(["Crème brûlée"], "en"))

    assert result == ("Burnt cream",)


def test_dict_chrome_client_sends_one_post_per_batch_and_aligns_by_position() -> None:
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "clients5.google.com"
        assert request.url.params["client"] == "dict-chrome-ex"
        titles = form_qs(request)
        requests.append(titles)
        return httpx.Response(200, json=[[f"{request.url.params['tl']}:{t}", "zh-CN"] for t in titles])

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = DictChromeClient(http_client, max_items=2)
    result = asyncio.run(client.translate_texts(["红烧肉", "", "Cách làm\nphở", "Борщ"], "en"))

    assert result == ("en:红烧肉", "", "en:Cách làm phở", "en:Борщ")
    assert requests == [["红烧肉", "Cách làm phở"], ["Борщ"]]


def test_wrapper_falls_back_to_gtx_and_backs_off_after_429() -> None:
    now = [1000.0]
    hits = {"clients5": 0, "gtx": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "clients5.google.com":
            hits["clients5"] += 1
            return httpx.Response(429)
        hits["gtx"] += 1
        query = form_q(request)
        return httpx.Response(200, json=gtx_payload(echo_batch(query, lambda t: f"G:{t}")))

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = WebGoogleTranslateClient(http_client, clock=lambda: now[0])

    assert asyncio.run(client.translate_texts(["红烧肉"])) == ("G:红烧肉",)
    assert asyncio.run(client.translate_texts(["面条"])) == ("G:面条",)
    assert hits == {"clients5": 1, "gtx": 2}

    now[0] += 121
    asyncio.run(client.translate_texts(["鸡蛋"]))
    assert hits["clients5"] == 2


def test_wrapper_raises_rate_limited_with_partial_when_all_backends_blocked() -> None:
    now = [0.0]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "clients5.google.com":
            titles = form_qs(request)
            if "坏" in titles:
                return httpx.Response(429)
            return httpx.Response(200, json=[[f"D:{t}", "zh"] for t in titles])
        return httpx.Response(429)

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = WebGoogleTranslateClient(
        http_client,
        backends=(DictChromeClient(http_client, max_items=1), GtxBatchClient(http_client)),
        clock=lambda: now[0],
    )

    with pytest.raises(RateLimitedError) as caught:
        asyncio.run(client.translate_texts(["好", "坏"]))
    assert caught.value.partial == {0: "D:好"}
    assert caught.value.retry_after == 120

    with pytest.raises(RateLimitedError):
        asyncio.run(client.translate_texts(["新"]))


def test_failures_without_rate_limit_are_not_reported_pending(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    service = TitleTranslationService(make_client(handler), tmp_path / "titles.json")

    with pytest.raises(TranslationError):
        asyncio.run(service.translate_titles_detailed(["坏"]))

    def partial_handler(request: httpx.Request) -> httpx.Response:
        query = form_q(request)
        if query.startswith("[0]"):
            reply = "\n\n\n\n".join(f"[{i}]\nok" for i, t in enumerate(batch_titles(query)) if t != "坏")
            return httpx.Response(200, json=gtx_payload(reply))
        return httpx.Response(500)

    service = TitleTranslationService(make_client(partial_handler), tmp_path / "titles2.json")
    result = asyncio.run(service.translate_titles_detailed(["好", "坏"]))
    assert result.translations == {"好": "ok"}
    assert result.pending == []
    assert result.retry_after_seconds == 0


def test_dict_chrome_client_retries_blank_items_once_as_a_batch() -> None:
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        titles = form_qs(request)
        requests.append(titles)
        first_call = len(requests) == 1
        return httpx.Response(200, json=[
            ["", "zh"] if first_call and t in ("鸡蛋", "面条") else [f"T:{t}", "zh"]
            for t in titles
        ])

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    result = asyncio.run(DictChromeClient(http_client).translate_texts(["红烧肉", "鸡蛋", "面条"]))

    assert result == ("T:红烧肉", "T:鸡蛋", "T:面条")
    assert requests == [["红烧肉", "鸡蛋", "面条"], ["鸡蛋", "面条"]]
