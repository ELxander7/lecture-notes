"""Тесты веб-слоя на подменённых репозитории и хранилище."""

from datetime import UTC, datetime, timedelta

import pytest
from app.db import STATUS_DONE, STATUS_QUEUED
from app.main import create_app


class FakeRepository:
    def __init__(self) -> None:
        self.jobs: list[dict] = []

    def create_job(self, title: str, video_url: str) -> str:
        job_id = f"job-{len(self.jobs) + 1}"
        self.jobs.append(
            {
                "job_id": job_id,
                "created_at": datetime.now(UTC),
                "title": title,
                "video_url": video_url,
                "status": STATUS_QUEUED,
                "error_message": "",
                "pdf_object_key": "",
            }
        )
        return job_id

    def list_jobs(self) -> list[dict]:
        return sorted(self.jobs, key=lambda job: job["created_at"], reverse=True)


class FakeQueue:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def send(self, queue_url: str, payload: dict, delay_seconds: int = 0) -> None:
        self.sent.append({"queue_url": queue_url, "payload": payload, "delay": delay_seconds})


class FakeStorage:
    def presigned_url(self, key: str, expires_in: int = 3600) -> str:
        return f"https://storage.yandexcloud.net/test-bucket/{key}?signature=fake"


@pytest.fixture()
def client():
    app = create_app(repository=FakeRepository(), queue=FakeQueue(), storage=FakeStorage())
    app.config.update(TESTING=True)
    return app.test_client()


def test_index_renders_form(client) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Название лекции" in response.get_data(as_text=True)


def test_create_job_redirects_to_list(client) -> None:
    response = client.post(
        "/jobs",
        data={"title": "ВвОТ: Лекция № 1", "video_url": "https://disk.yandex.ru/i/abc"},
    )
    assert response.status_code == 303
    assert response.headers["Location"].endswith("/jobs")


@pytest.mark.parametrize(
    "data",
    [
        {"title": "", "video_url": "https://disk.yandex.ru/i/abc"},
        {"title": "Лекция", "video_url": ""},
        {"title": "", "video_url": ""},
    ],
)
def test_create_job_requires_both_fields(client, data) -> None:
    response = client.post("/jobs", data=data)
    assert response.status_code == 400
    assert "Заполните оба обязательных поля" in response.get_data(as_text=True)


def test_jobs_sorted_newest_first(client) -> None:
    repo = FakeRepository()
    now = datetime.now(UTC)
    repo.jobs = [
        {
            "job_id": "old",
            "created_at": now - timedelta(hours=2),
            "title": "Старая",
            "video_url": "https://disk.yandex.ru/i/old",
            "status": STATUS_DONE,
            "error_message": "",
            "pdf_object_key": "pdf/old.pdf",
        },
        {
            "job_id": "new",
            "created_at": now,
            "title": "Новая",
            "video_url": "https://disk.yandex.ru/i/new",
            "status": STATUS_QUEUED,
            "error_message": "",
            "pdf_object_key": "",
        },
    ]
    app = create_app(repository=repo, queue=FakeQueue(), storage=FakeStorage())
    app.config.update(TESTING=True)

    body = app.test_client().get("/jobs").get_data(as_text=True)
    assert body.index("Новая") < body.index("Старая")


def test_pdf_link_only_for_done_jobs(client) -> None:
    repo = FakeRepository()
    now = datetime.now(UTC)
    repo.jobs = [
        {
            "job_id": "done",
            "created_at": now,
            "title": "Готовая",
            "video_url": "https://disk.yandex.ru/i/done",
            "status": STATUS_DONE,
            "error_message": "",
            "pdf_object_key": "pdf/done.pdf",
        },
        {
            "job_id": "queued",
            "created_at": now - timedelta(minutes=5),
            "title": "В очереди",
            "video_url": "https://disk.yandex.ru/i/queued",
            "status": STATUS_QUEUED,
            "error_message": "",
            "pdf_object_key": "",
        },
    ]
    app = create_app(repository=repo, queue=FakeQueue(), storage=FakeStorage())
    app.config.update(TESTING=True)

    body = app.test_client().get("/jobs").get_data(as_text=True)
    assert "pdf/done.pdf?signature=fake" in body
    assert "pdf/queued.pdf" not in body


def test_healthz(client) -> None:
    assert client.get("/healthz").json == {"status": "ok"}
