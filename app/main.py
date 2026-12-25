"""Веб-слой: форма создания задачи и список задач."""

from flask import Flask, redirect, render_template, request, url_for

from app.config import Config
from app.db import STATUS_DONE, JobRepository
from app.queue import Queue


def create_app(repository=None, queue=None) -> Flask:
    app = Flask(__name__)
    config = Config.from_env()
    repo = repository or JobRepository(config.ydb_endpoint, config.ydb_database)
    app.config["REPO"] = repo
    app.config["QUEUE"] = queue or Queue()
    app.config["CONFIG"] = config

    @app.get("/")
    def index():
        return render_template("index.html", error=None, title="", video_url="")

    @app.post("/jobs")
    def create_job():
        title = (request.form.get("title") or "").strip()
        video_url = (request.form.get("video_url") or "").strip()

        if not title or not video_url:
            return (
                render_template(
                    "index.html",
                    error="Заполните оба обязательных поля.",
                    title=title,
                    video_url=video_url,
                ),
                400,
            )

        job_id = repo.create_job(title=title, video_url=video_url)
        app.config["QUEUE"].send(config.queue_url_in, {"job_id": job_id, "stage": "validate"})
        return redirect(url_for("jobs"), code=303)

    @app.get("/jobs")
    def jobs():
        return render_template(
            "jobs.html",
            jobs=repo.list_jobs(),
            status_done=STATUS_DONE,
        )

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=Config.from_env().port)  # noqa: S104
