"""Storage backend factory — returns the configured backend as a singleton."""

from functools import lru_cache

from app.core.config import settings
from app.storage.base import StorageBackend


@lru_cache(maxsize=1)
def get_storage_backend() -> StorageBackend:
    if settings.storage_backend == "s3":
        from app.storage.s3_storage import S3StorageBackend
        return S3StorageBackend()
    if settings.storage_backend == "vercel_blob":
        from app.storage.vercel_blob_storage import VercelBlobStorageBackend
        return VercelBlobStorageBackend()
    from app.storage.local_storage import LocalStorageBackend
    return LocalStorageBackend()
