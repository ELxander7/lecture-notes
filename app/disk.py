"""Проверка публичной ссылки и скачивание файла с Яндекс Диска."""

import requests

DISK_API = "https://cloud-api.yandex.net/v1/disk/public/resources"


class DiskError(Exception):
    """Ошибка работы с публичной ссылкой Яндекс Диска."""


def validate_public_link(url: str, timeout: int = 15) -> dict:
    """Проверяет, что ссылка ведёт на доступный MP4-файл, и возвращает метаданные."""
    allowed = ("https://disk.yandex.", "https://disk.360.yandex.")
    if not url.startswith(allowed):
        raise DiskError("Ссылка на видеофайл некорректна: ожидается публичная ссылка Яндекс Диска.")

    try:
        response = requests.get(DISK_API, params={"public_key": url}, timeout=timeout)
    except requests.RequestException as exc:
        raise DiskError("Не удалось проверить ссылку на видеофайл.") from exc

    if response.status_code == 404:
        raise DiskError("Файл по ссылке недоступен.")
    if response.status_code >= 400:
        raise DiskError("Ссылка на видеофайл некорректна.")

    meta = response.json()
    if meta.get("type") != "file":
        raise DiskError("Ссылка ведёт не на файл.")
    if meta.get("mime_type") != "video/mp4":
        raise DiskError("Файл по ссылке не является видеофайлом в формате MP4.")
    return meta


def download_public(url: str, dest, timeout: int = 60) -> None:
    """Скачивает файл по публичной ссылке в локальный путь."""
    try:
        response = requests.get(DISK_API + "/download", params={"public_key": url}, timeout=timeout)
        response.raise_for_status()
        href = response.json()["href"]
        with requests.get(href, stream=True, timeout=timeout) as stream:
            stream.raise_for_status()
            with open(dest, "wb") as file:
                for chunk in stream.iter_content(chunk_size=1 << 20):
                    file.write(chunk)
    except (requests.RequestException, KeyError) as exc:
        raise DiskError("Не удалось скачать видеофайл по ссылке.") from exc
