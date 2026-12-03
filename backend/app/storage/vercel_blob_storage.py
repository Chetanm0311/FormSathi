"""Vercel Blob storage backend (private store).

Set STORAGE_BACKEND=vercel_blob and connect a *private* Blob store to the Vercel project.
On Vercel the SDK authenticates with the project's OIDC token + BLOB_STORE_ID, which Vercel
adds when the store is connected. Elsewhere it uses BLOB_READ_WRITE_TOKEN.

Private blobs have no public URL, and the Python SDK cannot create signed URLs, so files are
served through the authenticated /api/v1/documents/download/{name} route, the same way as the
local backend.
"""
import uuid
from io import BytesIO

from app.core.logging import logger
from app.storage.base import StorageBackend

_BLOB_SCHEME = "blob://"
_PREFIX = "documents/"


class VercelBlobStorageBackend(StorageBackend):
    def __init__(self) -> None:
        from vercel import blob  # imported lazily: only needed when this backend is selected

        self._blob = blob

    @staticmethod
    def _pathname(storage_reference: str) -> str:
        return storage_reference.removeprefix(_BLOB_SCHEME)

    async def upload(self, file_data: BytesIO, filename: str, content_type: str) -> str:
        pathname = f"{_PREFIX}{uuid.uuid4()}_{filename}"
        result = await self._blob.put_blob(
            pathname,
            file_data.getvalue(),
            access="private",
            content_type=content_type,
        )
        logger.info("Uploaded to Vercel Blob: %s", result.pathname)
        return f"{_BLOB_SCHEME}{result.pathname}"

    async def get_signed_url(self, storage_reference: str, expiry_seconds: int = 900) -> str:
        name = self._pathname(storage_reference).removeprefix(_PREFIX)
        return f"/api/v1/documents/download/{name}"

    async def read(self, storage_reference: str) -> bytes:
        result = await self._blob.get_blob(self._pathname(storage_reference), access="private")
        return result.body

    async def delete(self, storage_reference: str) -> None:
        await self._blob.delete_blob(self._pathname(storage_reference))
        logger.info("Deleted from Vercel Blob: %s", self._pathname(storage_reference))
