"""Конвейер обработки задачи: стадии и их диспетчеризация."""

import logging
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from app import disk, llm, pdf, speech
from app.db import STATUS_DONE, STATUS_ERROR, STATUS_RUNNING

log = logging.getLogger(__name__)

STAGE_VALIDATE = "validate"
STAGE_DOWNLOAD = "download"
STAGE_EXTRACT_AUDIO = "extract_audio"
STAGE_RECOGNIZE = "recognize"
STAGE_SUMMARIZE = "summarize"
STAGE_RENDER_PDF = "render_pdf"
STAGE_STORE = "store"

POLL_DELAY_SECONDS = 30


class PipelineError(Exception):
    """Ошибка стадии с понятным пользователю сообщением."""


@dataclass
class Context:
    repo: object
    storage: object
    queue: object
    config: object


def _tmp_key(job_id: str, name: str) -> str:
    return f"tmp/{job_id}/{name}"


def _enqueue_next(ctx: Context, job_id: str, stage: str, delay: int = 0) -> None:
    ctx.queue.send(
        ctx.config.queue_url_stages,
        {"job_id": job_id, "stage": stage},
        delay_seconds=delay,
    )


def stage_validate(job_id: str, ctx: Context) -> None:
    job = ctx.repo.get_job(job_id)
    try:
        disk.validate_public_link(job["video_url"])
    except disk.DiskError as exc:
        raise PipelineError(str(exc)) from exc
    ctx.repo.update_job(job_id, stage=STAGE_DOWNLOAD)
    _enqueue_next(ctx, job_id, STAGE_DOWNLOAD)


def stage_download(job_id: str, ctx: Context) -> None:
    job = ctx.repo.get_job(job_id)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "video.mp4"
        try:
            disk.download_public(job["video_url"], path)
        except disk.DiskError as exc:
            raise PipelineError(str(exc)) from exc
        key = _tmp_key(job_id, "video.mp4")
        ctx.storage.upload_file(path, key, "video/mp4")
    ctx.repo.update_job(job_id, video_key=key, stage=STAGE_EXTRACT_AUDIO)
    _enqueue_next(ctx, job_id, STAGE_EXTRACT_AUDIO)


def stage_extract_audio(job_id: str, ctx: Context) -> None:
    job = ctx.repo.get_job(job_id)
    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp) / "video.mp4"
        audio = Path(tmp) / "audio.wav"
        ctx.storage.download_file(job["video_key"], video)
        command = [
            "ffmpeg",
            "-y",
            "-i",
            str(video),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(audio),
        ]
        process = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
        if process.returncode != 0:
            raise PipelineError("Не удалось извлечь аудиодорожку из видеофайла.")
        key = _tmp_key(job_id, "audio.wav")
        ctx.storage.upload_file(audio, key, "audio/wav")
    ctx.repo.update_job(job_id, audio_key=key, stage=STAGE_RECOGNIZE)
    _enqueue_next(ctx, job_id, STAGE_RECOGNIZE)


def stage_recognize(job_id: str, ctx: Context) -> None:
    job = ctx.repo.get_job(job_id)
    operation_id = job.get("operation_id") or ""

    if not operation_id:
        uri = f"https://storage.yandexcloud.net/{ctx.config.bucket_name}/{job['audio_key']}"
        try:
            operation_id = speech.start_recognition(ctx.config.api_key, ctx.config.folder_id, uri)
        except speech.SpeechError as exc:
            raise PipelineError(str(exc)) from exc
        ctx.repo.update_job(job_id, operation_id=operation_id)
        _enqueue_next(ctx, job_id, STAGE_RECOGNIZE, delay=POLL_DELAY_SECONDS)
        return

    try:
        result = speech.get_recognition(ctx.config.api_key, operation_id)
    except speech.SpeechError as exc:
        raise PipelineError(str(exc)) from exc

    if not result["done"]:
        _enqueue_next(ctx, job_id, STAGE_RECOGNIZE, delay=POLL_DELAY_SECONDS)
        return

    text = result["text"].strip()
    if not text:
        raise PipelineError("Не удалось распознать речь в аудиодорожке.")
    key = _tmp_key(job_id, "transcript.txt")
    ctx.storage.put_bytes(key, text.encode("utf-8"), "text/plain; charset=utf-8")
    ctx.repo.update_job(job_id, transcript_key=key, stage=STAGE_SUMMARIZE)
    _enqueue_next(ctx, job_id, STAGE_SUMMARIZE)


def stage_summarize(job_id: str, ctx: Context) -> None:
    job = ctx.repo.get_job(job_id)
    transcript = ctx.storage.get_bytes(job["transcript_key"]).decode("utf-8")
    try:
        summary = llm.summarize(
            ctx.config.api_key, ctx.config.folder_id, ctx.config.llm_model, transcript
        )
    except llm.LlmError as exc:
        raise PipelineError(str(exc)) from exc
    key = _tmp_key(job_id, "summary.txt")
    ctx.storage.put_bytes(key, summary.encode("utf-8"), "text/plain; charset=utf-8")
    ctx.repo.update_job(job_id, summary_key=key, stage=STAGE_RENDER_PDF)
    _enqueue_next(ctx, job_id, STAGE_RENDER_PDF)


def stage_render_pdf(job_id: str, ctx: Context) -> None:
    job = ctx.repo.get_job(job_id)
    summary = ctx.storage.get_bytes(job["summary_key"]).decode("utf-8")
    data = pdf.render_pdf(job["title"], summary, ctx.config.pdf_font_path)
    key = f"pdf/{job_id}.pdf"
    ctx.storage.put_bytes(key, data, "application/pdf")
    ctx.repo.update_job(job_id, pdf_object_key=key, stage=STAGE_STORE)
    _enqueue_next(ctx, job_id, STAGE_STORE)


def stage_store(job_id: str, ctx: Context) -> None:
    ctx.repo.update_job(job_id, status=STATUS_DONE, stage="")


STAGES = {
    STAGE_VALIDATE: stage_validate,
    STAGE_DOWNLOAD: stage_download,
    STAGE_EXTRACT_AUDIO: stage_extract_audio,
    STAGE_RECOGNIZE: stage_recognize,
    STAGE_SUMMARIZE: stage_summarize,
    STAGE_RENDER_PDF: stage_render_pdf,
    STAGE_STORE: stage_store,
}


def run_stage(job_id: str, stage: str, ctx: Context) -> None:
    """Выполняет стадию; любая ошибка переводит задачу в статус «Ошибка»."""
    handler = STAGES.get(stage)
    if handler is None:
        ctx.repo.update_job(
            job_id,
            status=STATUS_ERROR,
            error_message=f"Неизвестная стадия обработки: {stage}",
        )
        return

    ctx.repo.update_job(job_id, status=STATUS_RUNNING, stage=stage)
    try:
        handler(job_id, ctx)
    except PipelineError as exc:
        log.warning("job %s stage %s failed: %s", job_id, stage, exc)
        ctx.repo.update_job(job_id, status=STATUS_ERROR, error_message=str(exc))
    except Exception as exc:  # noqa: BLE001
        log.exception("job %s stage %s crashed", job_id, stage)
        ctx.repo.update_job(
            job_id,
            status=STATUS_ERROR,
            error_message=f"Внутренняя ошибка на стадии «{stage}»: {exc}",
        )
