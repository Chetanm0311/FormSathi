"""Local filesystem storage backend — for development only."""

import os
import uuid
from io import BytesIO

from app.core.config import settings
from app.storage.base import StorageBackend

_LOCAL_SCHEME = "local://"


class LocalStorageBackend(StorageBackend):
    def __init__(self) -> None:
        self.base_path = os.path.abspath(settings.storage_local_path)
        os.makedirs(self.base_path, exist_ok=True)

    async def upload(self, file_data: BytesIO, filename: str, content_type: str) -> str:
        unique_name = f"{uuid.uuid4()}_{filename}"
        dest = os.path.join(self.base_path, unique_name)
        with open(dest, "wb") as f:
            f.write(file_data.read())
        return f"{_LOCAL_SCHEME}{unique_name}"

    async def get_signed_url(self, storage_reference: str, expiry_seconds: int = 900) -> str:
        # In local dev mode the "signed URL" is just a local path reference.
        # In a real deployment replace this with presigned URL generation.
        filename = storage_reference.removeprefix(_LOCAL_SCHEME)
        return f"/api/v1/documents/download/{filename}"

    async def delete(self, storage_reference: str) -> None:
        filename = storage_reference.removeprefix(_LOCAL_SCHEME)
        full_path = os.path.join(self.base_path, filename)
        if os.path.exists(full_path):
            os.remove(full_path)
