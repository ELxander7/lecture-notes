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
    PRIMARY KEY (job_id)
)
"""


class JobRepository:
    """Хранилище задач в YDB."""

    def __init__(self, endpoint: str, database: str) -> None:
        self._driver = ydb.Driver(
            endpoint=endpoint,
            database=database,
            credentials=ydb.iam.MetadataUrlCredentials(),
        )
        self._driver.wait(timeout=10, fail_on_error=True)
        self._pool = ydb.SessionPool(self._driver)

    def close(self) -> None:
        self._driver.stop()

    def ensure_schema(self) -> None:
        """Создаёт таблицу, если её ещё нет."""

        def callee(session: ydb.Session) -> None:
            session.execute_scheme(SCHEMA)

        with contextlib.suppress(ydb.SchemeError):
            self._pool.retry_operation_sync(callee)

    def create_job(self, title: str, video_url: str) -> str:
        job_id = str(uuid.uuid4())
        query = """
            DECLARE $job_id AS Utf8;
            DECLARE $created_at AS Timestamp;
            DECLARE $title AS Utf8;
            DECLARE $video_url AS Utf8;
            DECLARE $status AS Utf8;

            UPSERT INTO jobs
                (job_id, created_at, title, video_url, status, stage, error_message, pdf_object_key)
            VALUES
                ($job_id, $created_at, $title, $video_url, $status, "", "", "");
        """
        self._pool.execute_with_retries(
            query,
            {
                "$job_id": job_id,
                "$created_at": datetime.now(UTC),
                "$title": title,
                "$video_url": video_url,
                "$status": STATUS_QUEUED,
            },
        )
        return job_id

    def list_jobs(self) -> list[dict]:
        query = """
            SELECT job_id, created_at, title, video_url, status, error_message, pdf_object_key
            FROM jobs
            ORDER BY created_at DESC;
        """
        result_sets = self._pool.execute_with_retries(query)
        return [
            {
                "job_id": row["job_id"],
                "created_at": row["created_at"],
                "title": row["title"],
                "video_url": row["video_url"],
                "status": row["status"],
                "error_message": row["error_message"],
                "pdf_object_key": row["pdf_object_key"],
            }
            for row in result_sets[0].rows
        ]
