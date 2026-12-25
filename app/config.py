"""Конфигурация приложения из переменных окружения."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    """Параметры, которые задаются окружением контейнера."""

    ydb_endpoint: str
    ydb_database: str
    bucket_name: str
    port: int
    queue_url_in: str
    queue_url_stages: str
    folder_id: str
    api_key: str
    llm_model: str
    pdf_font_path: str

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            ydb_endpoint=os.environ.get("YDB_ENDPOINT", ""),
            ydb_database=os.environ.get("YDB_DATABASE", ""),
            bucket_name=os.environ.get("BUCKET_NAME", ""),
            port=int(os.environ.get("PORT", "8080")),
            queue_url_in=os.environ.get("QUEUE_URL_IN", ""),
            queue_url_stages=os.environ.get("QUEUE_URL_STAGES", ""),
            folder_id=os.environ.get("YC_FOLDER_ID", ""),
            api_key=os.environ.get("YC_API_KEY", ""),
            llm_model=os.environ.get("LLM_MODEL", "yandexgpt-lite"),
            pdf_font_path=os.environ.get(
                "PDF_FONT_PATH", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
            ),
        )
