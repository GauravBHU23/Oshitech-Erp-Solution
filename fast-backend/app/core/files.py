"""Shared image-upload validation/storage — direct port of
backend/apps/accounts/serializers.py's validate_profile_photo_file (also reused,
with a tighter per-field size limit, by backend/apps/stre/serializers.py's
_image() for registration photo/signature uploads) and
backend/apps/accounts/models.py's profile_photo_upload_path.

Validates magic bytes, decodes with Pillow (rejects corrupt/decompression-bomb
files), checks size and pixel dimensions, then saves to the SAME on-disk layout
Django uses (MEDIA_ROOT/profile-photos/<owner_id>/<uuid>.<ext>) so either backend
can read a photo the other one saved. Serving the file back over HTTP (with its
owner/role access checks) is accounts-app scope and lands in a later phase —
this module only covers upload-time validation and the disk write.
"""
import uuid
from io import BytesIO
from pathlib import Path

from fastapi import UploadFile
from PIL import Image

from app.config import get_settings
from app.core.errors import ApiError

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_DIMENSION = 4000  # pixels, either side

_MAGIC_EXTENSIONS: list[tuple[bytes, str]] = [
    (b"\xff\xd8\xff", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"GIF87a", ".gif"),
    (b"GIF89a", ".gif"),
]


def _detect_extension(header: bytes) -> str | None:
    for magic, extension in _MAGIC_EXTENSIONS:
        if header.startswith(magic):
            return extension
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return ".webp"
    return None


async def validate_image_upload(upload: UploadFile, *, field: str, max_bytes: int = MAX_IMAGE_BYTES) -> bytes:
    """Reads the whole upload into memory, validates it, and returns its bytes —
    the caller still has to actually write them (see save_profile_photo /
    app/stre/files.py's save_registration_file)."""
    content = await upload.read()
    if len(content) > max_bytes:
        raise ApiError(400, {field: [f"Image must be {max_bytes // (1024 * 1024)} MB or smaller."]})
    if _detect_extension(content[:12]) is None:
        raise ApiError(400, {field: ["Upload a JPG, PNG, GIF, or WebP image."]})
    try:
        with Image.open(BytesIO(content)) as img:
            img.verify()
        with Image.open(BytesIO(content)) as img:
            width, height = img.size
    except Exception as exc:  # noqa: BLE001 — any decode failure means a bad/unsafe image
        raise ApiError(400, {field: ["This image file is corrupted or unsupported."]}) from exc
    if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
        raise ApiError(400, {field: [f"Image dimensions must be {MAX_IMAGE_DIMENSION}×{MAX_IMAGE_DIMENSION} pixels or smaller."]})
    return content


async def validate_profile_photo_upload(upload: UploadFile) -> bytes:
    return await validate_image_upload(upload, field="profile_photo", max_bytes=MAX_IMAGE_BYTES)


def save_profile_photo(owner_id: uuid.UUID, content: bytes) -> str:
    """Writes to MEDIA_ROOT/profile-photos/<owner_id>/<uuid>.<ext> and returns the
    stored relative path (what Django's FileField.name holds) — e.g.
    "profile-photos/<owner_id>/<hex>.jpg"."""
    extension = _detect_extension(content[:12]) or ".jpg"
    relative_path = f"profile-photos/{owner_id}/{uuid.uuid4().hex}{extension}"
    absolute_path = Path(get_settings().media_root) / relative_path
    absolute_path.parent.mkdir(parents=True, exist_ok=True)
    absolute_path.write_bytes(content)
    return relative_path
