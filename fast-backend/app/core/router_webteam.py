"""Port of backend/apps/core/webteam.py — public Web Team page, managed by the Super Admin."""
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import log_action
from app.core.deps import AuthenticatedUser, get_db_session
from app.core.errors import ApiError
from app.core.files import _detect_extension, validate_image_upload
from app.core.models import WebTeamMember
from app.core.router_mentors import CONTENT_TYPES, _bool, _form, _media, require_super_admin

router = APIRouter(tags=["web-team"])
PUBLIC_FIELDS = ["name", "role", "group", "organization", "skills", "email", "linkedin_url", "github_url", "portfolio_url"]
GROUPS = {"mentor", "lead", "developer", "designer", "member"}
LIMITS = {"role": 120, "organization": 180, "skills": 300}
URL_FIELDS = ("linkedin_url", "github_url", "portfolio_url")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _photo_url(member: WebTeamMember):
    if not member.photo:
        return None
    return f"/api/v1/web-team/{member.id}/photo/?v={int(member.updated_at.timestamp())}"


def _public(member: WebTeamMember) -> dict:
    return {"id": str(member.id), **{f: getattr(member, f) for f in PUBLIC_FIELDS}, "photo_url": _photo_url(member)}


def _out(member: WebTeamMember) -> dict:
    return {**_public(member), "display_order": member.display_order, "is_published": member.is_published,
            "created_at": member.created_at, "updated_at": member.updated_at}


def _delete_photo(member: WebTeamMember):
    if member.photo:
        _media(member.photo).unlink(missing_ok=True)
        member.photo = ""


def _save_photo(content: bytes) -> str:
    extension = _detect_extension(content[:12]) or ".jpg"
    relative = f"web-team/{uuid.uuid4().hex}{extension}"
    target = _media(relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return relative


async def _apply(member: WebTeamMember, form, *, creating: bool):
    errors = {}
    if "name" in form or creating:
        name = str(form.get("name") or "").strip()
        if len(name) < 2:
            errors["name"] = ["Enter the member's name."]
        member.name = name
    for field, limit in LIMITS.items():
        if field in form:
            value = str(form.get(field) or "").strip()
            if len(value) > limit:
                errors[field] = [f"Ensure this field has no more than {limit} characters."]
            setattr(member, field, value)
    if "group" in form or creating:
        group = str(form.get("group") or "developer")
        if group not in GROUPS:
            errors["group"] = [f'"{group}" is not a valid choice.']
        member.group = group
    if "email" in form:
        email = str(form.get("email") or "").strip()
        if email and not EMAIL_RE.match(email):
            errors["email"] = ["Enter a valid email address."]
        member.email = email
    for field in URL_FIELDS:
        if field in form:
            url = str(form.get(field) or "").strip()
            if url and not re.match(r"^https?://\S+\.\S+", url):
                errors[field] = ["Enter a valid URL."]
            setattr(member, field, url[:200])
    if "display_order" in form:
        try:
            number = int(form.get("display_order") or 0)
        except (TypeError, ValueError):
            number = -1
        if number < 0:
            errors["display_order"] = ["Enter a valid number."]
        else:
            member.display_order = number
    if creating or "is_published" in form:
        member.is_published = _bool(form.get("is_published"), True)
    photo = form.get("photo")
    if photo is not None and hasattr(photo, "read") and getattr(photo, "filename", ""):
        content = await validate_image_upload(photo, field="photo")
        if not errors:
            _delete_photo(member)
            member.photo = _save_photo(content)
    elif _bool(form.get("remove_photo"), False):
        _delete_photo(member)
    if errors:
        raise ApiError(400, errors)


async def _get(db, member_id):
    member = await db.get(WebTeamMember, member_id)
    if member is None:
        raise HTTPException(404, {"detail": "Not found."})
    return member


@router.get("/web-team/")
async def public_web_team(db: AsyncSession = Depends(get_db_session)):
    rows = (await db.execute(select(WebTeamMember).where(WebTeamMember.is_published.is_(True)).order_by(WebTeamMember.display_order, WebTeamMember.name))).scalars().all()
    return {"results": [_public(m) for m in rows]}


@router.get("/web-team/{member_id}/photo/")
async def public_web_team_photo(member_id: uuid.UUID, db: AsyncSession = Depends(get_db_session)):
    member = (await db.execute(select(WebTeamMember).where(WebTeamMember.id == member_id, WebTeamMember.is_published.is_(True)))).scalar_one_or_none()
    if member is None or not member.photo or not _media(member.photo).exists():
        raise HTTPException(404, {"detail": "Not found."})
    extension = member.photo.rsplit(".", 1)[-1].lower()
    return FileResponse(_media(member.photo), media_type=CONTENT_TYPES.get(extension, "application/octet-stream"), headers={"Cache-Control": "public, max-age=86400"})


@router.get("/manage/web-team/")
async def list_members(db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    rows = (await db.execute(select(WebTeamMember).order_by(WebTeamMember.display_order, WebTeamMember.name))).scalars().all()
    return [_out(m) for m in rows]


@router.post("/manage/web-team/", status_code=201)
async def create_member(request: Request, db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    member = WebTeamMember(role="", organization="", skills="", photo="", email="", linkedin_url="", github_url="", portfolio_url="", display_order=0)
    await _apply(member, await _form(request), creating=True)
    db.add(member)
    await db.flush()
    await log_action(db, request, "web_team_member_created", user_id=current.user.id, model_name="WebTeamMember", object_id=member.id, changes={"name": member.name})
    await db.commit()
    await db.refresh(member)
    return _out(member)


@router.get("/manage/web-team/{member_id}/")
async def get_member(member_id: uuid.UUID, db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    return _out(await _get(db, member_id))


async def _update_member(member_id: uuid.UUID, request: Request, db: AsyncSession, current: AuthenticatedUser, *, creating: bool):
    member = await _get(db, member_id)
    await _apply(member, await _form(request), creating=creating)
    await log_action(db, request, "web_team_member_updated", user_id=current.user.id, model_name="WebTeamMember", object_id=member.id, changes={"name": member.name, "published": member.is_published})
    await db.commit()
    await db.refresh(member)
    return _out(member)


@router.patch("/manage/web-team/{member_id}/", operation_id="patch_web_team_member")
async def update_member(member_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    return await _update_member(member_id, request, db, current, creating=False)


@router.put("/manage/web-team/{member_id}/", operation_id="replace_web_team_member")
async def replace_member(member_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    return await _update_member(member_id, request, db, current, creating=True)


@router.delete("/manage/web-team/{member_id}/", status_code=204)
async def delete_member(member_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    member = await _get(db, member_id)
    await log_action(db, request, "web_team_member_deleted", user_id=current.user.id, model_name="WebTeamMember", object_id=member.id, changes={"name": member.name})
    _delete_photo(member)
    await db.delete(member)
    await db.commit()
    return Response(status_code=204)
