"""Отправка сообщений в Yandex Message Queue (SQS-совместимый API)."""

import json

import boto3
from botocore.config import Config as BotoConfig

ENDPOINT = "https://message-queue.api.cloud.yandex.net"


class Queue:
    """Клиент очереди. Учётные данные берутся из окружения (AWS_*)."""

    def __init__(self, endpoint_url: str = ENDPOINT) -> None:
        self._client = boto3.client(
            "sqs",
            endpoint_url=endpoint_url,
            region_name="ru-central1",
            config=BotoConfig(signature_version="s3v4"),
        )

    def send(self, queue_url: str, payload: dict, delay_seconds: int = 0) -> None:
        self._client.send_message(
            QueueUrl=queue_url,
            MessageBody=json.dumps(payload, ensure_ascii=False),
            DelaySeconds=delay_seconds,
        )
