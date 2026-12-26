"""Работа с YDB: схема таблицы задач и репозиторий."""

import contextlib
import uuid
from datetime import UTC, datetime

import ydb

STATUS_QUEUED = "В очереди"
STATUS_RUNNING = "В обработке"
STATUS_DONE = "Успешно завершено"
STATUS_ERROR = "Ошибка"

SCHEMA = """
CREATE TABLE jobs (
    job_id Utf8,
    created_at Timestamp,
    title Utf8,
    video_url Utf8,
    status Utf8,
    stage Utf8,
    error_message Utf8,
    pdf_object_key Utf8,
    video_key Utf8,
    audio_key Utf8,
    transcript_key Utf8,
    summary_key Utf8,
    operation_id Utf8,
    PRIMARY KEY (job_id)
)
"""

_JOB_COLUMNS = (
    "job_id",
    "created_at",
    "title",
    "video_url",
    "status",
    "stage",
    "error_message",
    "pdf_object_key",
    "video_key",
    "audio_key",
    "transcript_key",
    "summary_key",
    "operation_id",
)

_UPDATABLE = {
    "status",
    "stage",
    "error_message",
    "pdf_object_key",
    "video_key",
    "audio_key",
    "transcript_key",
    "summary_key",
    "operation_id",
}


def _to_datetime(value):
    """YDB возвращает Timestamp как микросекунды — приводим к datetime."""
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1_000_000, UTC)
    return value


class JobRepository:
    """Хранилище задач в YDB."""

    def __init__(self, endpoint: str, database: str) -> None:
        self._endpoint = endpoint
        self._database = database
        self._driver = None
        self._pool = None

    def _connect(self) -> ydb.SessionPool:
        """Ленивое подключение: драйвер создаётся при первом обращении к базе."""
        if self._pool is None:
            driver = ydb.Driver(
                endpoint=self._endpoint.split("?", 1)[0].rstrip("/"),
                database=self._database,
                credentials=ydb.iam.MetadataUrlCredentials(),
            )
            driver.wait(timeout=90)
            self._driver = driver
            self._pool = ydb.SessionPool(driver)
            self.ensure_schema()
        return self._pool

    def close(self) -> None:
        if self._driver is not None:
            self._driver.stop()

    def _execute(self, query: str, params: dict | None = None):
        """Выполняет запрос с повторами через пул сессий."""

        def callee(session: ydb.Session):
            prepared = session.prepare(query)
            tx = session.transaction(ydb.SerializableReadWrite())
            return tx.execute(prepared, parameters=params or {}, commit_tx=True)

        return self._connect().retry_operation_sync(callee)

    def ensure_schema(self) -> None:
        """Создаёт таблицу, если её ещё нет."""

        def callee(session: ydb.Session) -> None:
            session.execute_scheme(SCHEMA)

        with contextlib.suppress(ydb.SchemeError):
            self._connect().retry_operation_sync(callee)

    def create_job(self, title: str, video_url: str) -> str:
        job_id = str(uuid.uuid4())
        query = """
            DECLARE $job_id AS Utf8;
            DECLARE $title AS Utf8;
            DECLARE $video_url AS Utf8;
            DECLARE $status AS Utf8;

            UPSERT INTO jobs (
                job_id, created_at, title, video_url, status, stage,
                error_message, pdf_object_key, video_key, audio_key,
                transcript_key, summary_key, operation_id
            )
            VALUES (
                $job_id, CurrentUtcTimestamp(), $title, $video_url, $status, "",
                "", "", "", "", "", "", ""
            );
        """
        self._execute(
            query,
            {
                "$job_id": job_id,
                "$title": title,
                "$video_url": video_url,
                "$status": STATUS_QUEUED,
            },
        )
        return job_id

    def get_job(self, job_id: str) -> dict | None:
        query = f"""
            DECLARE $job_id AS Utf8;
            SELECT {", ".join(_JOB_COLUMNS)} FROM jobs WHERE job_id = $job_id;
        """
        result_sets = self._execute(query, {"$job_id": job_id})
        rows = result_sets[0].rows
        if not rows:
            return None
        return {
            name: _to_datetime(rows[0][name]) if name == "created_at" else rows[0][name]
            for name in _JOB_COLUMNS
        }

    def list_jobs(self) -> list[dict]:
        query = f"""
            SELECT {", ".join(_JOB_COLUMNS)} FROM jobs;
        """
        result_sets = self._execute(query)
        if not result_sets or not result_sets[0].rows:
            return []
        jobs = [
            {
                name: _to_datetime(row[name]) if name == "created_at" else row[name]
                for name in _JOB_COLUMNS
            }
            for row in result_sets[0].rows
        ]
        return sorted(jobs, key=lambda job: job["created_at"], reverse=True)

    def update_job(self, job_id: str, **fields: str) -> None:
        unknown = set(fields) - _UPDATABLE
        if unknown:
            raise ValueError(f"Неизвестные поля задачи: {sorted(unknown)}")
        if not fields:
            return

        declarations = ["DECLARE $job_id AS Utf8;"]
        assignments = []
        params: dict[str, str] = {"$job_id": job_id}
        for name, value in fields.items():
            declarations.append(f"DECLARE ${name} AS Utf8;")
            assignments.append(f"{name} = ${name}")
            params[f"${name}"] = value or ""

        query = (
            "\n".join(declarations)
            + f"\nUPDATE jobs SET {', '.join(assignments)} WHERE job_id = $job_id;"
        )
        self._execute(query, params)
