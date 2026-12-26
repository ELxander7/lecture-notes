"""Асинхронное распознавание речи в Yandex SpeechKit (API v3)."""

import json
import os

import requests

STT_URL = "https://stt.api.cloud.yandex.net/stt/v3/recognizeFileAsync"
GET_RECOGNITION_URL = "https://stt.api.cloud.yandex.net/stt/v3/getRecognition"
OPERATION_URL = "https://operation.api.cloud.yandex.net/operations/{operation_id}"


class SpeechError(Exception):
    """Ошибка распознавания речи."""


def start_recognition(api_key: str, folder_id: str, uri: str, timeout: int = 30) -> str:
    """Запускает асинхронное распознавание файла из Object Storage, возвращает id операции."""
    payload = {
        "uri": uri,
        "recognitionModel": {
            "model": "general",
            "audioFormat": {"containerAudio": {"containerAudioType": "WAV"}},
        },
        "textNormalization": {"textNormalization": "TEXT_NORMALIZATION_ENABLED"},
    }
    headers = {"Authorization": f"Api-Key {api_key}", "x-folder-id": folder_id}
    try:
        response = requests.post(STT_URL, json=payload, headers=headers, timeout=timeout)
    except requests.RequestException as exc:
        raise SpeechError("Не удалось запустить распознавание речи.") from exc
    if response.status_code >= 400:
        raise SpeechError(
            f"Не удалось запустить распознавание речи (HTTP {response.status_code}): "
            f"{response.text[:300]}"
        )
    return response.json()["id"]


def get_recognition(api_key: str, operation_id: str, timeout: int = 30) -> dict:
    """Возвращает состояние операции и распознанный текст, если операция завершена."""
    headers = {"Authorization": f"Api-Key {api_key}"}
    folder_id = os.environ.get("YC_FOLDER_ID", "")
    if folder_id:
        headers["x-folder-id"] = folder_id

    try:
        response = requests.get(
            OPERATION_URL.format(operation_id=operation_id), headers=headers, timeout=timeout
        )
    except requests.RequestException as exc:
        raise SpeechError("Не удалось получить результат распознавания речи.") from exc
    if response.status_code >= 400:
        raise SpeechError(
            f"Не удалось получить результат распознавания речи (HTTP {response.status_code}): "
            f"{response.text[:300]}"
        )

    data = response.json()
    if not data.get("done"):
        return {"done": False, "text": ""}

    try:
        rec = requests.get(
            GET_RECOGNITION_URL,
            params={"operation_id": operation_id},
            headers=headers,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise SpeechError("Не удалось получить текст распознавания речи.") from exc
    if rec.status_code >= 400:
        raise SpeechError(
            f"Не удалось получить текст распознавания речи (HTTP {rec.status_code}): "
            f"{rec.text[:300]}"
        )

    return {"done": True, "text": _parse_ndjson(rec.text)}


def _parse_ndjson(body: str) -> str:
    """Собирает финальные фрагменты текста из ответа getRecognition."""
    chunks = []
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            chunks.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    if not chunks:
        try:
            chunks = [json.loads(body)]
        except json.JSONDecodeError:
            return ""

    parts: list[str] = []

    def collect_final(node) -> None:
        if isinstance(node, dict):
            if "final" in node and isinstance(node["final"], dict):
                for alternative in node["final"].get("alternatives", []):
                    text = (alternative.get("text") or "").strip()
                    if not text:
                        words = alternative.get("words") or []
                        text = " ".join((word.get("text") or "").strip() for word in words).strip()
                    if text:
                        parts.append(text)
            for value in node.values():
                collect_final(value)
        elif isinstance(node, list):
            for item in node:
                collect_final(item)

    for chunk in chunks:
        collect_final(chunk)
    return " ".join(parts)
