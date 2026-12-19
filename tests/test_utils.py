"""Tests for YouTube input parsing helpers."""

from backend.utils import extract_playlist_id, parse_channel_input


def test_parse_channel_handle_url() -> None:
    identifier = parse_channel_input("https://www.youtube.com/@willhdq")

    assert identifier.kind == "handle"
    assert identifier.value == "@willhdq"
    assert identifier.to_query_params() == {"forHandle": "@willhdq"}


def test_parse_channel_id() -> None:
    identifier = parse_channel_input("UC_x5XG1OV2P6uZZ5FSM9Ttw")

    assert identifier.kind == "id"
    assert identifier.to_query_params() == {"id": "UC_x5XG1OV2P6uZZ5FSM9Ttw"}


def test_extract_playlist_id_from_url() -> None:
    playlist_id = extract_playlist_id(
        "https://www.youtube.com/playlist?list=PL1234567890ABC"
    )

    assert playlist_id == "PL1234567890ABC"


def test_extract_playlist_id_from_raw_text() -> None:
    playlist_id = extract_playlist_id("PLabcdefghijklmno")

    assert playlist_id == "PLabcdefghijklmno"


def test_extract_playlist_id_rejects_placeholder_text() -> None:
    playlist_id = extract_playlist_id("PLAYLIST_URL_OR_ID")

    assert playlist_id == ""
