"""Port of backend/apps/core/feedback.py — public website feedback → testimonials."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel as Schema
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import get_client_ip, log_action
from app.core.deps import AuthenticatedUser, get_current_user_optional, get_db_session
from app.core.errors import ApiError
from app.core.files import _detect_extension, validate_image_upload
from app.core.models import WebsiteFeedback
from app.core.router_mentors import CONTENT_TYPES, _media, require_super_admin
from app.core.security.captcha import CaptchaError, check_captcha_and_turnstile
from app.core.security.rate_limit import shared_ip_rate_limit

router = APIRouter(tags=["website-feedback"])
PUBLIC_LIMIT = 60


class FeedbackIn(Schema):
    name: str = ""
    designation: str = ""
    rating: int | None = None
    message: str = ""
    captcha_id: str | None = None
    captcha: str = ""
    turnstile_token: str | None = None


class FeedbackPatch(Schema):
    is_published: bool


def _public(item: WebsiteFeedback) -> dict:
    return {"id": str(item.id), "name": item.name, "designation": item.designation,
            "rating": item.rating, "message": item.message,
            "photo_url": f"/api/v1/website-feedback/{item.id}/photo/?v={int(item.updated_at.timestamp())}" if item.photo else None,
            "created_at": item.created_at}


def _admin(item: WebsiteFeedback) -> dict:
    return {**_public(item), "is_published": item.is_published}


@router.get("/website-feedback/", dependencies=[Depends(shared_ip_rate_limit(scope="public_site_overview", limit=60, window_seconds=60))])
async def public_feedback(db: AsyncSession = Depends(get_db_session)):
    published = WebsiteFeedback.is_published.is_(True)
    count, average = (await db.execute(select(func.count(WebsiteFeedback.id), func.avg(WebsiteFeedback.rating)).where(published))).one()
    rows = (await db.execute(select(WebsiteFeedback).where(published).order_by(WebsiteFeedback.created_at.desc()).limit(PUBLIC_LIMIT))).scalars().all()
    return {"count": count, "average": round(float(average), 1) if average else None, "results": [_public(r) for r in rows]}


@router.post("/website-feedback/", status_code=201, dependencies=[Depends(shared_ip_rate_limit(scope="website_feedback", limit=5, window_seconds=3600))])
async def create_feedback(request: Request, db: AsyncSession = Depends(get_db_session),
                          current: AuthenticatedUser | None = Depends(get_current_user_optional)):
    photo: UploadFile | None = None
    if request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        form = await request.form()
        body = FeedbackIn(name=str(form.get("name") or ""), designation=str(form.get("designation") or ""),
                          rating=form.get("rating"), message=str(form.get("message") or ""),
                          captcha_id=str(form.get("captcha_id") or "") or None, captcha=str(form.get("captcha") or ""),
                          turnstile_token=str(form.get("turnstile_token") or "") or None)
        uploaded = form.get("photo")
        if uploaded is not None and hasattr(uploaded, "read") and getattr(uploaded, "filename", ""):
            photo = uploaded
    else:
        try:
            body = FeedbackIn.model_validate(await request.json())
        except Exception as exc:  # noqa: BLE001
            raise ApiError(400, "Enter your feedback details.") from exc
    if current is None:
        try:
            await check_captcha_and_turnstile(db, body.captcha_id, body.captcha, body.turnstile_token,
                                              get_client_ip(request, use_x_forwarded_for=False, num_proxies=None))
        except CaptchaError as exc:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"captcha": [str(exc)]})
    errors: dict[str, list[str]] = {}
    name = " ".join(body.name.split())
    designation = " ".join(body.designation.split())
    message = body.message.strip()
    if len(name) < 2:
        errors["name"] = ["Enter your name."]
    elif len(name) > 80:
        errors["name"] = ["Ensure this field has no more than 80 characters."]
    if len(designation) > 100:
        errors["designation"] = ["Ensure this field has no more than 100 characters."]
    if body.rating is None or not 1 <= body.rating <= 5:
        errors["rating"] = ["Choose a rating from 1 to 5 stars."]
    if len(message) < 10:
        errors["message"] = ["Write at least 10 characters."]
    elif len(message) > 600:
        errors["message"] = ["Ensure this field has no more than 600 characters."]
    if errors:
        raise ApiError(400, errors)
    photo_bytes = await validate_image_upload(photo, field="photo") if photo else None
    item = WebsiteFeedback(name=name, designation=designation, rating=body.rating, message=message, is_published=True)
    if photo_bytes:
        extension = _detect_extension(photo_bytes[:12]) or ".jpg"
        item.photo = f"website-feedback/{uuid.uuid4().hex}{extension}"
        target = _media(item.photo)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(photo_bytes)
    db.add(item)
    try:
        await db.commit()
        await db.refresh(item)
    except Exception:
        if item.photo:
            _media(item.photo).unlink(missing_ok=True)
        await db.rollback()
        raise
    return _public(item)


@router.get("/manage/website-feedback/")
async def list_feedback(db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(require_super_admin)):
    rows = (await db.execute(select(WebsiteFeedback).order_by(WebsiteFeedback.created_at.desc()))).scalars().all()
    return [_admin(r) for r in rows]


async def _get(db, feedback_id):
    item = await db.get(WebsiteFeedback, feedback_id)
    if item is None:
        raise HTTPException(404, {"detail": "Not found."})
    return item


@router.patch("/manage/website-feedback/{feedback_id}/")
async def update_feedback(feedback_id: uuid.UUID, body: FeedbackPatch, request: Request, db: AsyncSession = Depends(get_db_session),
                          current: AuthenticatedUser = Depends(require_super_admin)):
    item = await _get(db, feedback_id)
    item.is_published = body.is_published
    await log_action(db, request, "website_feedback_updated", user_id=current.user.id, model_name="WebsiteFeedback", object_id=item.id, changes={"published": item.is_published})
    await db.commit()
    await db.refresh(item)
    return _admin(item)


@router.delete("/manage/website-feedback/{feedback_id}/", status_code=204)
async def delete_feedback(feedback_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db_session),
                          current: AuthenticatedUser = Depends(require_super_admin)):
    item = await _get(db, feedback_id)
    await log_action(db, request, "website_feedback_deleted", user_id=current.user.id, model_name="WebsiteFeedback", object_id=item.id, changes={"name": item.name, "rating": item.rating})
    if item.photo:
        _media(item.photo).unlink(missing_ok=True)
    await db.delete(item)
    await db.commit()
    return Response(status_code=204)


@router.get("/website-feedback/{feedback_id}/photo/")
async def feedback_photo(feedback_id: uuid.UUID, db: AsyncSession = Depends(get_db_session)):
    item = await db.get(WebsiteFeedback, feedback_id)
    if item is None or not item.is_published or not item.photo:
        raise HTTPException(404, {"detail": "Not found."})
    extension = item.photo.rsplit(".", 1)[-1].lower()
    return FileResponse(_media(item.photo), media_type=CONTENT_TYPES.get(extension, "application/octet-stream"),
                        headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"})
