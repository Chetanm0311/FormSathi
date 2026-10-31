"""Abstract storage backend interface.

PostgreSQL stores only a storage_reference string (URI).
File bytes live in the concrete backend (local FS or S3).

To swap backends: change STORAGE_BACKEND in .env — no application code changes.
"""

from abc import ABC, abstractmethod
from io import BytesIO


class StorageBackend(ABC):
    @abstractmethod
    async def upload(self, file_data: BytesIO, filename: str, content_type: str) -> str:
        """Upload file bytes and return a storage reference URI."""

    @abstractmethod
    async def get_signed_url(self, storage_reference: str, expiry_seconds: int = 900) -> str:
        """Return a short-lived signed URL for downloading the file."""

    @abstractmethod
    async def delete(self, storage_reference: str) -> None:
        """Permanently delete the file from storage."""
