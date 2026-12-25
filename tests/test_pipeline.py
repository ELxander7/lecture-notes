"""Тесты конвейера на подменённых внешних сервисах."""

from pathlib import Path

from app import disk, llm, pdf, speech
from app.db import STATUS_DONE, STATUS_ERROR, STATUS_RUNNING
from app.pipeline import Context, run_stage
from app.worker import parse_event


class FakeRepo:
    def __init__(self, job: dict) -> None:
        self.job = dict(job)

    def get_job(self, job_id: str) -> dict:
        return dict(self.job)

    def update_job(self, job_id: str, **fields: str) -> None:
        self.job.update(fields)


class FakeStorage:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def put_bytes(self, key: str, data: bytes, content_type: str = "") -> None:
        self.objects[key] = data

    def get_bytes(self, key: str) -> bytes:
        return self.objects[key]

    def upload_file(self, path, key: str, content_type: str = "") -> None:
        self.objects[key] = Path(path).read_bytes()

    def download_file(self, key: str, path) -> None:
        Path(path).write_bytes(self.objects[key])


class FakeQueue:
    def __init__(self) -> None:
        self.sent: list[tuple[dict, int]] = []

    def send(self, queue_url: str, payload: dict, delay_seconds: int = 0) -> None:
        self.sent.append((payload, delay_seconds))


class FakeConfig:
    bucket_name = "test-bucket"
    folder_id = "folder"
    api_key = "key"
    llm_model = "yandexgpt-lite"
    pdf_font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    queue_url_in = "in"
    queue_url_stages = "stages"


def make_ctx(job: dict) -> tuple[Context, FakeRepo]:
    repo = FakeRepo(job)
    ctx = Context(repo=repo, storage=FakeStorage(), queue=FakeQueue(), config=FakeConfig())
    return ctx, repo


def test_validate_invalid_link_sets_error() -> None:
    ctx, repo = make_ctx({"job_id": "1", "video_url": "invalid-url"})
    run_stage("1", "validate", ctx)
    assert repo.job["status"] == STATUS_ERROR
    assert "некорректна" in repo.job["error_message"].lower()


def test_validate_ok_enqueues_download(monkeypatch) -> None:
    monkeypatch.setattr(disk, "validate_public_link", lambda url: {"mime_type": "video/mp4"})
    ctx, repo = make_ctx({"job_id": "1", "video_url": "https://disk.yandex.ru/i/abc"})
    run_stage("1", "validate", ctx)
    assert repo.job["status"] == STATUS_RUNNING
    assert ctx.queue.sent == [({"job_id": "1", "stage": "download"}, 0)]


def test_recognize_starts_operation_and_polls(monkeypatch) -> None:
    monkeypatch.setattr(speech, "start_recognition", lambda key, folder, uri: "op-1")
    ctx, repo = make_ctx({"job_id": "1", "audio_key": "tmp/1/audio.wav"})
    run_stage("1", "recognize", ctx)
    assert repo.job["operation_id"] == "op-1"
    assert ctx.queue.sent == [({"job_id": "1", "stage": "recognize"}, 30)]


def test_recognize_done_stores_transcript(monkeypatch) -> None:
    monkeypatch.setattr(
        speech, "get_recognition", lambda key, op: {"done": True, "text": "текст лекции"}
    )
    ctx, repo = make_ctx({"job_id": "1", "operation_id": "op-1"})
    run_stage("1", "recognize", ctx)
    assert ctx.storage.objects["tmp/1/transcript.txt"] == "текст лекции".encode()
    assert ctx.queue.sent == [({"job_id": "1", "stage": "summarize"}, 0)]


def test_summarize_stores_summary(monkeypatch) -> None:
    monkeypatch.setattr(llm, "summarize", lambda key, folder, model, text: "конспект")
    ctx, repo = make_ctx({"job_id": "1", "transcript_key": "tmp/1/transcript.txt"})
    ctx.storage.objects["tmp/1/transcript.txt"] = "текст".encode()
    run_stage("1", "summarize", ctx)
    assert ctx.storage.objects["tmp/1/summary.txt"] == "конспект".encode()
    assert ctx.queue.sent == [({"job_id": "1", "stage": "render_pdf"}, 0)]


def test_render_pdf_stores_pdf(monkeypatch) -> None:
    monkeypatch.setattr(pdf, "render_pdf", lambda title, body, font: b"%PDF-1.4")
    ctx, repo = make_ctx({"job_id": "1", "title": "Лекция", "summary_key": "tmp/1/summary.txt"})
    ctx.storage.objects["tmp/1/summary.txt"] = "конспект".encode()
    run_stage("1", "render_pdf", ctx)
    assert ctx.storage.objects["pdf/1.pdf"] == b"%PDF-1.4"
    assert repo.job["pdf_object_key"] == "pdf/1.pdf"
    assert ctx.queue.sent == [({"job_id": "1", "stage": "store"}, 0)]


def test_store_sets_done() -> None:
    ctx, repo = make_ctx({"job_id": "1"})
    run_stage("1", "store", ctx)
    assert repo.job["status"] == STATUS_DONE


def test_unknown_stage_sets_error() -> None:
    ctx, repo = make_ctx({"job_id": "1"})
    run_stage("1", "nope", ctx)
    assert repo.job["status"] == STATUS_ERROR


def test_parse_event_handles_trigger_payload() -> None:
    body = {
        "messages": [{"details": {"message": {"body": '{"job_id": "1", "stage": "validate"}'}}}]
    }
    assert parse_event(body) == {"job_id": "1", "stage": "validate"}
    assert parse_event({"job_id": "2"}) == {"job_id": "2"}
