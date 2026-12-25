from functools import lru_cache

from supabase import create_client

from app.core.config import (
    SUPABASE_URL,
    SUPABASE_SECRET_KEY,
    SUPABASE_STORAGE_BUCKET,
)


@lru_cache(maxsize=1)
def _get_supabase_client():
    """Create and reuse the authenticated Supabase client."""

    if not SUPABASE_URL:
        raise RuntimeError("SUPABASE_URL is not configured.")

    if not SUPABASE_SECRET_KEY:
        raise RuntimeError(
            "SUPABASE_SECRET_KEY is not configured."
        )

    if not SUPABASE_STORAGE_BUCKET:
        raise RuntimeError(
            "SUPABASE_STORAGE_BUCKET is not configured."
        )

    return create_client(
        SUPABASE_URL,
        SUPABASE_SECRET_KEY,
    )


def _get_bucket():
    """Return the configured private storage bucket."""

    return _get_supabase_client().storage.from_(
        SUPABASE_STORAGE_BUCKET
    )


def _is_not_found_error(exc: Exception) -> bool:
    """Identify storage errors indicating a missing object."""

    status_code = getattr(exc, "status_code", None)

    if status_code == 404:
        return True

    message = str(exc).lower()

    return (
        "object not found" in message
        or "file not found" in message
        or "not found" in message
    )


def upload_storage_object(
    object_path: str,
    content: bytes,
    content_type: str,
    upsert: bool = False,
) -> None:
    """Upload content into the configured Supabase bucket."""

    if not object_path:
        raise ValueError("Storage object path cannot be empty.")

    if not isinstance(content, bytes) or not content:
        raise ValueError("Storage content must be non-empty bytes.")

    try:
        _get_bucket().upload(
            path=object_path,
            file=content,
            file_options={
                "content-type": content_type,
                "upsert": str(upsert).lower(),
            },
        )

    except Exception as exc:
        raise OSError(
            "Unable to upload the file to Supabase Storage."
        ) from exc


def download_storage_object(
    object_path: str,
) -> bytes:
    """Download an object from Supabase Storage."""

    if not object_path:
        raise ValueError("Storage object path cannot be empty.")

    try:
        content = _get_bucket().download(object_path)

        if not isinstance(content, (bytes, bytearray)):
            raise OSError(
                "Supabase Storage returned an invalid file response."
            )

        return bytes(content)

    except OSError:
        raise

    except Exception as exc:
        if _is_not_found_error(exc):
            raise FileNotFoundError(
                "The requested object does not exist in cloud storage."
            ) from exc

        raise OSError(
            "Unable to download the file from Supabase Storage."
        ) from exc


def delete_storage_object(
    object_path: str,
) -> None:
    """Delete an object from Supabase Storage."""

    if not object_path:
        raise ValueError("Storage object path cannot be empty.")

    try:
        _get_bucket().remove([object_path])

    except Exception as exc:
        raise OSError(
            "Unable to delete the file from Supabase Storage."
        ) from exc