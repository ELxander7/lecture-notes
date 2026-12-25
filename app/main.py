"""Веб-слой: форма создания задачи и список задач."""

from flask import Flask, redirect, render_template, request, url_for

from app.config import Config
from app.db import STATUS_DONE, JobRepository
from app.queue import Queue
from app.storage import Storage


def create_app(repository=None, queue=None, storage=None) -> Flask:
    app = Flask(__name__)
    config = Config.from_env()
    repo = repository or JobRepository(config.ydb_endpoint, config.ydb_database)
    app.config["REPO"] = repo
    app.config["QUEUE"] = queue or Queue()
    app.config["STORAGE"] = storage or Storage(config.bucket_name)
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
        items = repo.list_jobs()
        storage = app.config["STORAGE"]
        for job in items:
            job["pdf_url"] = ""
            if job["status"] == STATUS_DONE and job["pdf_object_key"]:
                job["pdf_url"] = storage.presigned_url(job["pdf_object_key"])
        return render_template("jobs.html", jobs=items, status_done=STATUS_DONE)

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.get("/debug")
    def debug():
        import socket
        import time

        import requests

        out = {}
        started = time.time()

        try:
            resp = requests.get(
                "http://169.254.169.254/computeMetadata/v1/instance/"
                "service-accounts/default/token",
                headers={"Metadata-Flavor": "Google"},
                timeout=5,
            )
            out["metadata"] = {"status": resp.status_code, "body": resp.text[:200]}
        except Exception as exc:  # noqa: BLE001
            out["metadata"] = f"{type(exc).__name__}: {exc}"

        try:
            sock = socket.create_connection(("ydb.serverless.yandexcloud.net", 2135), timeout=5)
            sock.close()
            out["tcp_ydb"] = "ok"
        except Exception as exc:  # noqa: BLE001
            out["tcp_ydb"] = f"{type(exc).__name__}: {exc}"

        try:
            import ydb

            drv = ydb.Driver(
                endpoint=config.ydb_endpoint.split("?", 1)[0].rstrip("/"),
                database=config.ydb_database,
                credentials=ydb.iam.MetadataUrlCredentials(),
            )
            drv.wait(timeout=15)
            out["ydb_driver"] = "ok"
            drv.stop()
        except Exception as exc:  # noqa: BLE001
            out["ydb_driver"] = f"{type(exc).__name__}: {exc}"

        out["elapsed"] = round(time.time() - started, 2)
        return out

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=Config.from_env().port)  # noqa: S104
