"""Асинхронное распознавание речи в Yandex SpeechKit (API v3)."""

import requests

STT_URL = "https://stt.api.cloud.yandex.net/stt/v3/recognizeFileAsync"
OPERATION_URL = "https://operation.api.cloud.yandex.net/operations/{operation_id}"


class SpeechError(Exception):
    """Ошибка распознавания речи."""


def start_recognition(api_key: str, folder_id: str, uri: str, timeout: int = 30) -> str:
    """Запускает асинхронное распознавание файла из Object Storage, возвращает id операции."""
    payload = {
        "uri": uri,
        "recognitionModel": {
            "model": "general",
            "audioFormat": {"containerAudioType": "WAV"},
        },
        "textNormalization": {"textNormalization": "TEXT_NORMALIZATION_ENABLED"},
    }
    headers = {"Authorization": f"Api-Key {api_key}", "x-folder-id": folder_id}
    try:
        response = requests.post(STT_URL, json=payload, headers=headers, timeout=timeout)
    except requests.RequestException as exc:
        raise SpeechError("Не удалось запустить распознавание речи.") from exc
    if response.status_code >= 400:
        raise SpeechError("Не удалось запустить распознавание речи.")
    return response.json()["id"]


def get_recognition(api_key: str, operation_id: str, timeout: int = 30) -> dict:
    """Возвращает состояние операции и распознанный текст, если операция завершена."""
    headers = {"Authorization": f"Api-Key {api_key}"}
    try:
        response = requests.get(
            OPERATION_URL.format(operation_id=operation_id), headers=headers, timeout=timeout
        )
    except requests.RequestException as exc:
        raise SpeechError("Не удалось получить результат распознавания речи.") from exc
    if response.status_code >= 400:
        raise SpeechError("Не удалось получить результат распознавания речи.")

    data = response.json()
    done = bool(data.get("done"))
    return {"done": done, "text": _collect_text(data) if done else ""}


def _collect_text(node) -> str:
    """Собирает фрагменты текста из ответа операции."""
    parts: list[str] = []

    def walk(value) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if key == "text" and isinstance(item, str):
                    parts.append(item)
                else:
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(node)
    return " ".join(part.strip() for part in parts if part.strip())
