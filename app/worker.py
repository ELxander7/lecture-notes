"""Обработчик очереди: точка входа Serverless Container."""

import json
import logging

from flask import Flask, request

from app.config import Config
from app.db import JobRepository
from app.pipeline import Context, run_stage
from app.queue import Queue
from app.storage import Storage

log = logging.getLogger(__name__)


def parse_event(body) -> dict:
    """Достаёт полезную нагрузку из тела запроса триггера."""
    if isinstance(body, dict) and "messages" in body:
        message = body["messages"][0]
        raw = message.get("details", {}).get("message", {}).get("body", "")
        return json.loads(raw) if isinstance(raw, str) else raw
    return body if isinstance(body, dict) else {}


def create_worker_app(repo=None, storage=None, queue=None, config=None) -> Flask:
    app = Flask(__name__)
    config = config or Config.from_env()
    ctx = Context(
        repo=repo or JobRepository(config.ydb_endpoint, config.ydb_database),
        storage=storage or Storage(config.bucket_name),
        queue=queue or Queue(),
        config=config,
    )

    @app.post("/")
    def handle():
        payload = parse_event(request.get_json(force=True, silent=True) or {})
        job_id = payload.get("job_id")
        stage = payload.get("stage", "validate")
        if not job_id:
            return {"error": "job_id is required"}, 400
        run_stage(job_id, stage, ctx)
        return {"ok": True}

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    return app


# Имя для gunicorn: APP_MODULE=app.worker:create_app()
create_app = create_worker_app
