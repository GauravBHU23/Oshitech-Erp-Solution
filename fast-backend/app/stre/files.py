"""Port of backend/apps/stre/models.py's photo_path/signature_path upload-to
callables and the _image() validator in backend/apps/stre/serializers.py (same
2 MB photo / 1 MB signature limits, layered on top of the shared image checks
in app/core/files.py), plus apps/core/validators.py's validate_pdf_file for
StreNotice attachment uploads (10 MB, magic-byte "%PDF-" check)."""
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.config import get_settings
from app.core.errors import ApiError
from app.core.files import _detect_extension, validate_image_upload

PHOTO_MAX_BYTES = 2 * 1024 * 1024
SIGNATURE_MAX_BYTES = 1 * 1024 * 1024
PDF_MAX_BYTES = 10 * 1024 * 1024


async def validate_snapshot(upload: UploadFile) -> bytes:
    from io import BytesIO
    from PIL import Image

    limit = 1024 * 1024
    if upload.content_type != "image/jpeg" or (upload.size is not None and upload.size > limit):
        raise ApiError(400, {"image": ["Upload a JPEG snapshot up to 1 MB."]})
    content = await validate_image_upload(upload, field="image", max_bytes=limit)
    try:
        with Image.open(BytesIO(content)) as photo:
            if photo.format != "JPEG" or max(photo.size) > 1920:
                raise ApiError(400, {"image": ["Upload a JPEG up to 1920 pixels per side."]})
            photo.load()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ApiError(400, {"image": ["Invalid JPEG snapshot."]}) from exc
    return content


async def validate_registration_photo(upload: UploadFile) -> bytes:
    return await validate_image_upload(upload, field="photo", max_bytes=PHOTO_MAX_BYTES)


async def validate_registration_signature(upload: UploadFile) -> bytes:
    return await validate_image_upload(upload, field="signature", max_bytes=SIGNATURE_MAX_BYTES)


def save_registration_file(exam_id: uuid.UUID, kind: str, content: bytes) -> str:
    """Writes to MEDIA_ROOT/stre/<exam_id>/<kind>/<uuid>.<ext> and returns the
    stored relative path — matches Django's _upload()/photo_path()/signature_path()."""
    extension = _detect_extension(content[:12]) or ".jpg"
    relative_path = f"stre/{exam_id}/{kind}/{uuid.uuid4().hex}{extension}"
    absolute_path = Path(get_settings().media_root) / relative_path
    absolute_path.parent.mkdir(parents=True, exist_ok=True)
    absolute_path.write_bytes(content)
    return relative_path


def delete_registration_file(relative_path: str) -> None:
    if not relative_path:
        return
    path = Path(get_settings().media_root) / relative_path
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


async def validate_notice_attachment(upload: UploadFile) -> bytes:
    if not (upload.filename or "").lower().endswith(".pdf"):
        raise ApiError(400, {"attachment": ["Upload a PDF file (.pdf)."]})
    content = await upload.read()
    if len(content) > PDF_MAX_BYTES:
        raise ApiError(400, {"attachment": [f"PDF must be {PDF_MAX_BYTES // (1024 * 1024)} MB or smaller."]})
    if not content.startswith(b"%PDF-"):
        raise ApiError(400, {"attachment": ["This file is not a valid PDF."]})
    return content


def save_notice_attachment(notice_id: uuid.UUID, content: bytes) -> str:
    relative_path = f"stre/notices/{notice_id}/{uuid.uuid4().hex}.pdf"
    absolute_path = Path(get_settings().media_root) / relative_path
    absolute_path.parent.mkdir(parents=True, exist_ok=True)
    absolute_path.write_bytes(content)
    return relative_path


def delete_notice_attachment(relative_path: str) -> None:
    delete_registration_file(relative_path)
