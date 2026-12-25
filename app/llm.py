"""Формирование конспекта генеративной моделью Yandex AI Studio."""

import requests

LLM_URL = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
MAX_CHARS = 12000

SYSTEM_PROMPT = (
    "Ты помогаешь студентам. По расшифровке лекции составь связный конспект на языке лекции: "
    "основные темы, определения и выводы. Не пересказывай дословно, сокращай. "
    "Пиши структурированным текстом с абзацами."
)


class LlmError(Exception):
    """Ошибка обращения к генеративной модели."""


def _complete(api_key: str, folder_id: str, model: str, prompt: str, timeout: int = 120) -> str:
    payload = {
        "modelUri": f"gpt://{folder_id}/{model}",
        "completionOptions": {"stream": False, "temperature": 0.3, "maxTokens": 2000},
        "messages": [
            {"role": "system", "text": SYSTEM_PROMPT},
            {"role": "user", "text": prompt},
        ],
    }
    headers = {"Authorization": f"Api-Key {api_key}", "x-folder-id": folder_id}
    try:
        response = requests.post(LLM_URL, json=payload, headers=headers, timeout=timeout)
    except requests.RequestException as exc:
        raise LlmError("Не удалось сформировать конспект лекции.") from exc
    if response.status_code >= 400:
        raise LlmError("Не удалось сформировать конспект лекции.")
    return response.json()["result"]["alternatives"][0]["message"]["text"].strip()


def split_text(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Режет текст на части по абзацам, чтобы уложиться в контекст модели."""
    chunks: list[str] = []
    current = ""
    for paragraph in text.split("\n\n"):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if len(current) + len(paragraph) + 2 > max_chars and current:
            chunks.append(current)
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}".strip()
    if current:
        chunks.append(current)
    return chunks


def summarize(api_key: str, folder_id: str, model: str, text: str) -> str:
    """Формирует конспект; длинный текст обрабатывается по частям."""
    chunks = split_text(text)
    if not chunks:
        raise LlmError("Пустая расшифровка лекции.")
    if len(chunks) == 1:
        return _complete(api_key, folder_id, model, chunks[0])

    partials = [
        _complete(api_key, folder_id, model, f"Часть {index} из {len(chunks)}.\n\n{chunk}")
        for index, chunk in enumerate(chunks, start=1)
    ]
    merged = "\n\n".join(partials)
    return _complete(
        api_key,
        folder_id,
        model,
        f"Объедини части конспекта в один связный конспект без повторов.\n\n{merged}",
    )
