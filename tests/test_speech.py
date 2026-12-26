"""Тесты разбора ответа SpeechKit getRecognition."""

from app.speech import _parse_ndjson


def test_parse_single_json_response() -> None:
    body = (
        '{"result":{"sessionUuid":{"uuid":"x"},"final":{"alternatives":'
        '[{"words":[{"text":"привет","startTimeMs":"0","endTimeMs":"500"}],'
        '"text":"привет мир"}]}}}'
    )
    assert _parse_ndjson(body) == "привет мир"


def test_parse_words_fallback() -> None:
    body = '{"result":{"final":{"alternatives":[{"words":[{"text":"раз"},{"text":"два"}]}]}}}'
    assert _parse_ndjson(body) == "раз два"


def test_parse_ndjson_lines() -> None:
    body = (
        '{"final":{"alternatives":[{"text":"первый"}]}}\n'
        '{"final":{"alternatives":[{"text":"второй"}]}}'
    )
    assert _parse_ndjson(body) == "первый второй"


def test_parse_empty() -> None:
    assert _parse_ndjson("") == ""
