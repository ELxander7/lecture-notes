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

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            ydb_endpoint=os.environ.get("YDB_ENDPOINT", ""),
            ydb_database=os.environ.get("YDB_DATABASE", ""),
            bucket_name=os.environ.get("BUCKET_NAME", ""),
            port=int(os.environ.get("PORT", "8080")),
        )
