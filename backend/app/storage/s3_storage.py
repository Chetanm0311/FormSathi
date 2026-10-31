"""AWS S3 (and S3-compatible) storage backend.

Drop-in replacement for LocalStorageBackend.
Set STORAGE_BACKEND=s3 and configure AWS_* env vars to enable.
"""

import uuid
from io import BytesIO

import boto3
from botocore.exceptions import ClientError

from app.core.config import settings
from app.core.logging import logger
from app.storage.base import StorageBackend

_S3_SCHEME = "s3://"


class S3StorageBackend(StorageBackend):
    def __init__(self) -> None:
        self.bucket = settings.s3_bucket_name
        self.client = boto3.client(
            "s3",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )

    def _key_from_ref(self, storage_reference: str) -> str:
        return storage_reference.removeprefix(f"{_S3_SCHEME}{self.bucket}/")

    async def upload(self, file_data: BytesIO, filename: str, content_type: str) -> str:
        key = f"documents/{uuid.uuid4()}_{filename}"
        self.client.upload_fileobj(
            file_data,
            self.bucket,
            key,
            ExtraArgs={"ContentType": content_type, "ServerSideEncryption": "AES256"},
        )
        logger.info("Uploaded to S3: %s/%s", self.bucket, key)
        return f"{_S3_SCHEME}{self.bucket}/{key}"

    async def get_signed_url(self, storage_reference: str, expiry_seconds: int = 900) -> str:
        key = self._key_from_ref(storage_reference)
        try:
            url = self.client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": key},
                ExpiresIn=expiry_seconds,
            )
            return url
        except ClientError as exc:
            logger.error("Failed to generate presigned URL: %s", exc)
            raise

    async def delete(self, storage_reference: str) -> None:
        key = self._key_from_ref(storage_reference)
        self.client.delete_object(Bucket=self.bucket, Key=key)
        logger.info("Deleted from S3: %s/%s", self.bucket, key)
