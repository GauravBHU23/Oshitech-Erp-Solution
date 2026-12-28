"""Port of backend/apps/core/mentors.py — About-page mentors (separate from teachers)."""
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.audit import log_action
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.files import _detect_extension, validate_image_upload
from app.core.models import Mentor
from app.core.roles import Role

router = APIRouter(tags=["mentors"])
CONTENT_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif", "webp": "image/webp"}
PUBLIC_FIELDS = ["name", "designation", "organization", "domain", "experience_years", "bio", "linkedin_url"]


async def require_super_admin(current: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    if current.user.role != Role.SUPER_ADMIN.value:
        raise HTTPException(status.HTTP_403_FORBIDDEN, {"detail": "You do not have permission to perform this action."})
    return current


def _photo_url(mentor: Mentor):
    if not mentor.photo:
        return None
    return f"/api/v1/mentors/{mentor.id}/photo/?v={int(mentor.updated_at.timestamp())}"


def _out(mentor: Mentor) -> dict:
    return {"id": str(mentor.id), **{f: getattr(mentor, f) for f in PUBLIC_FIELDS},
            "display_order": mentor.display_order, "is_published": mentor.is_published,
            "photo_url": _photo_url(mentor), "created_at": mentor.created_at, "updated_at": mentor.updated_at}


def _media(path: str) -> Path:
    return Path(get_settings().media_root) / path


def _delete_photo(mentor: Mentor):
    if mentor.photo:
        _media(mentor.photo).unlink(missing_ok=True)
        mentor.photo = ""


def _save_photo(content: bytes) -> str:
    extension = _detect_extension(content[:12]) or ".jpg"
    relative = f"mentors/{uuid.uuid4().hex}{extension}"
    target = _media(relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return relative


def _bool(value, default):
    if value is None:
        return default
    return str(value).lower() in {"true", "1", "on", "yes"}


async def _apply(mentor: Mentor, form, *, creating: bool):
    errors = {}
    if "name" in form or creating:
        name = str(form.get("name") or "").strip()
        if len(name) < 2:
            errors["name"] = ["Enter the mentor's name."]
        mentor.name = name
    for field, limit in (("designation", 150), ("organization", 150), ("domain", 150), ("linkedin_url", 200)):
        if field in form:
            mentor.__setattr__(field, str(form.get(field) or "").strip()[:limit])
    if "bio" in form:
        bio = str(form.get("bio") or "")
        if len(bio) > 1200:
            errors["bio"] = ["Ensure this field has no more than 1200 characters."]
        mentor.bio = bio
    for field in ("experience_years", "display_order"):
        if field in form:
            try:
                number = int(form.get(field) or 0)
            except (TypeError, ValueError):
                number = -1
            if number < 0 or (field == "experience_years" and number > 70):
                errors[field] = ["Enter experience in years (0–70)." if field == "experience_years" else "Enter a valid number."]
            else:
                setattr(mentor, field, number)
    if creating or "is_published" in form:
        mentor.is_published = _bool(form.get("is_published"), True)
    photo = form.get("photo")
    if photo is not None and hasattr(photo, "read") and getattr(photo, "filename", ""):
        content = await validate_image_upload(photo, field="photo")
        if not errors:
            _delete_photo(mentor)
            mentor.photo = _save_photo(content)
    elif _bool(form.get("remove_photo"), False):
        _delete_photo(mentor)
    if errors:
        raise ApiError(400, errors)


async def _form(request: Request):
    if request.headers.get("content-type", "").startswith("application/json"):
        return await request.json()
    return await request.form()


@router.get("/mentors/")
async def public_mentors(db: AsyncSession = Depends(get_db_session)):
    rows = (await db.execute(select(Mentor).where(Mentor.is_published.is_(True)).order_by(Mentor.display_order, Mentor.name))).scalars().all()
    return {"results": [{"id": str(m.id), **{f: getattr(m, f) for f in PUBLIC_FIELDS}, "photo_url": _photo_url(m)} for m in rows]}


@router.get("/mentors/{mentor_id}/photo/")
async def public_mentor_photo(mentor_id: uuid.UUID, db: AsyncSession = Depends(get_db_session)):
    mentor = (await db.execute(select(Mentor).where(Mentor.id == mentor_id, Mentor.is_published.is_(True)))).scalar_one_or_none()
    if mentor is None or not mentor.photo or not _media(mentor.photo).exists():
        raise HTTPException(404, {"detail": "Not found."})
    extension = mentor.photo.rsplit(".", 1)[-1].lower()
    return FileResponse(_media(mentor.photo), media_type=CONTENT_TYPES.get(extension, "application/octet-stream"), headers={"Cache-Control": "public, max-age=86400"})


@router.get("/manage/mentors/")
async def list_mentors(db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    rows = (await db.execute(select(Mentor).order_by(Mentor.display_order, Mentor.name))).scalars().all()
    return [_out(m) for m in rows]


@router.post("/manage/mentors/", status_code=201)
async def create_mentor(request: Request, db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    mentor = Mentor(designation="", organization="", domain="", bio="", photo="", linkedin_url="", experience_years=0, display_order=0)
    await _apply(mentor, await _form(request), creating=True)
    db.add(mentor)
    await db.flush()
    await log_action(db, request, "mentor_created", user_id=current.user.id, model_name="Mentor", object_id=mentor.id, changes={"name": mentor.name})
    await db.commit()
    await db.refresh(mentor)
    return _out(mentor)


async def _get(db, mentor_id):
    mentor = await db.get(Mentor, mentor_id)
    if mentor is None:
        raise HTTPException(404, {"detail": "Not found."})
    return mentor


@router.get("/manage/mentors/{mentor_id}/")
async def get_mentor(mentor_id: uuid.UUID, db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    return _out(await _get(db, mentor_id))


async def _update_mentor(mentor_id: uuid.UUID, request: Request, db: AsyncSession, current: AuthenticatedUser, *, creating: bool):
    mentor = await _get(db, mentor_id)
    await _apply(mentor, await _form(request), creating=creating)
    await log_action(db, request, "mentor_updated", user_id=current.user.id, model_name="Mentor", object_id=mentor.id, changes={"name": mentor.name, "published": mentor.is_published})
    await db.commit()
    await db.refresh(mentor)
    return _out(mentor)


@router.patch("/manage/mentors/{mentor_id}/", operation_id="patch_mentor")
async def update_mentor(mentor_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    return await _update_mentor(mentor_id, request, db, current, creating=False)


@router.put("/manage/mentors/{mentor_id}/", operation_id="replace_mentor")
async def replace_mentor(mentor_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    return await _update_mentor(mentor_id, request, db, current, creating=True)


@router.delete("/manage/mentors/{mentor_id}/", status_code=204)
async def delete_mentor(mentor_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    mentor = await _get(db, mentor_id)
    await log_action(db, request, "mentor_deleted", user_id=current.user.id, model_name="Mentor", object_id=mentor.id, changes={"name": mentor.name})
    _delete_photo(mentor)
    await db.delete(mentor)
    await db.commit()
    return Response(status_code=204)
