"""Работа с приватным бакетом Object Storage."""

import boto3
from botocore.config import Config as BotoConfig

ENDPOINT = "https://storage.yandexcloud.net"


class Storage:
    """Обёртка над S3-совместимым API Object Storage."""

    def __init__(self, bucket: str, endpoint_url: str = ENDPOINT) -> None:
        self._bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            region_name="ru-central1",
            config=BotoConfig(signature_version="s3v4"),
        )

    def put_bytes(
        self, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> None:
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=content_type)

    def get_bytes(self, key: str) -> bytes:
        return self._client.get_object(Bucket=self._bucket, Key=key)["Body"].read()

    def upload_file(self, path, key: str, content_type: str = "application/octet-stream") -> None:
        self._client.upload_file(
            str(path), self._bucket, key, ExtraArgs={"ContentType": content_type}
        )

    def download_file(self, key: str, path) -> None:
        self._client.download_file(self._bucket, key, str(path))

    def presigned_url(self, key: str, expires_in: int = 3600) -> str:
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": key},
            ExpiresIn=expires_in,
        )
