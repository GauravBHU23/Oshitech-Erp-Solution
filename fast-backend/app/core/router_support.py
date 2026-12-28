"""Port of backend/apps/core/views.py's SupportRequestCollectionView,
PublicSupportRequestTrackingView, WebsiteLiveChatStartView, WebsiteLiveChatMessagesView,
WebsiteLiveChatCloseView, WebsiteLiveChatReopenView, WebsiteLiveChatMessageDetailView,
SupportRequestMessagesView, SupportRequestDetailView."""
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import delete as sa_delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import get_client_ip, log_action
from app.core.crud_base import check_roles
from app.core.deps import AuthenticatedUser, get_current_user, get_current_user_optional, get_db_session
from app.core.errors import ApiError
from app.core.models import SupportMessage, SupportRequest
from app.core.pagination import PageParams, paginate
from app.core.roles import ADMIN_ONLY, Role
from app.core.schemas_support import (
    LiveChatStartIn,
    LiveChatStartOut,
    SupportMessageCreateIn,
    SupportMessageOut,
    SupportRequestCreateIn,
    SupportRequestCreateOut,
    SupportRequestListOut,
    SupportRequestOut,
    SupportRequestStatusIn,
    SupportRequestTrackOut,
)
from app.core.security.captcha import CaptchaError, check_captcha_and_turnstile
from app.core.security.rate_limit import shared_ip_rate_limit
from app.core.support_bot import automated_support_reply
from app.schools.models import School

router = APIRouter(tags=["support"])

_CATEGORY_LABELS = {
    "login": "Login problem",
    "bug": "Website issue",
    "account": "Account help",
    "question": "Question",
    "admission": "Admission enquiry",
    "contact": "Contact / general enquiry",
    "fees": "Fees enquiry",
    "demo": "Book a demo",
    "project": "Custom ERP / software project",
    "other": "Other",
}


def _client_ip(request: Request) -> str | None:
    return get_client_ip(request, use_x_forwarded_for=False, num_proxies=None)


async def _support_thread(db: AsyncSession, ticket: SupportRequest) -> list[dict]:
    messages: list[dict] = []
    if ticket.message:
        messages.append({
            "id": f"initial-{ticket.id}",
            "sender_type": "visitor",
            "sender_name": ticket.name or "Visitor",
            "body": ticket.message,
            "created_at": ticket.created_at,
        })
    rows = (
        await db.execute(
            select(SupportMessage).where(SupportMessage.conversation_id == ticket.id).order_by(SupportMessage.created_at)
        )
    ).scalars().all()
    for row in rows:
        messages.append(SupportMessageOut.model_validate(row).model_dump())
    return messages


# ---------------------------------------------------------------- admin ticket list/create


@router.get("/support-requests/", response_model=SupportRequestListOut)
async def list_support_requests(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    stmt = select(SupportRequest).order_by(SupportRequest.updated_at.desc())
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(SupportRequest.school_id == current.user.school_id)
    page = await paginate(db, stmt, params, request)

    open_count_stmt = select(func.count()).select_from(SupportRequest).where(SupportRequest.status == "open")
    if current.user.role != Role.SUPER_ADMIN.value:
        open_count_stmt = open_count_stmt.where(SupportRequest.school_id == current.user.school_id)
    open_count = (await db.execute(open_count_stmt)).scalar_one()

    school_ids = {row.school_id for row in page["results"] if row.school_id}
    school_names = {}
    if school_ids:
        rows = (await db.execute(select(School.id, School.name).where(School.id.in_(school_ids)))).all()
        school_names = {row.id: row.name for row in rows}

    results = [
        SupportRequestOut(
            id=str(row.id), name=row.name, phone=row.phone, email=row.email, role=row.role,
            school_name=school_names.get(row.school_id), category=row.category, subject=row.subject,
            message=row.message, status=row.status, created_at=row.created_at, updated_at=row.updated_at,
        )
        for row in page["results"]
    ]
    return SupportRequestListOut(count=page["count"], next=page["next"], previous=page["previous"], results=results, open_count=open_count)


@router.post(
    "/support-requests/", response_model=SupportRequestCreateOut, status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(shared_ip_rate_limit(scope="support", limit=10, window_seconds=3600))],
)
async def create_support_request(
    body: SupportRequestCreateIn,
    request: Request,
    current: AuthenticatedUser | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db_session),
):
    if current is None:
        try:
            await check_captcha_and_turnstile(db, body.captcha_id, body.captcha, body.turnstile_token, _client_ip(request))
        except CaptchaError as exc:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"captcha": [str(exc)]})

    name, phone, email, role, school_id = body.name, body.phone, body.email, "guest", None
    if current is not None:
        email = current.user.email
        role = current.user.role
        school_id = current.user.school_id
    else:
        if not email:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["Email is required so the admin can reply."]})
        code = body.school_code.strip()
        if code:
            school = (await db.execute(select(School).where(School.code.ilike(code), School.is_active.is_(True)))).scalar_one_or_none()
            if school is None:
                raise ApiError(status.HTTP_400_BAD_REQUEST, {"school_code": ["Enter a valid school code or leave it blank."]})
            school_id = school.id

    tracking_token = secrets.token_urlsafe(32)
    tracking_hash = hashlib.sha256(tracking_token.encode("utf-8")).hexdigest()
    ticket = SupportRequest(
        reporter_id=current.user.id if current is not None else None,
        school_id=school_id, name=name, phone=phone, email=email, role=role,
        category=body.category, subject=body.subject, message=body.message,
        tracking_token_hash=tracking_hash,
    )
    db.add(ticket)
    await db.commit()
    return SupportRequestCreateOut(id=str(ticket.id), status=ticket.status, tracking_token=tracking_token)


# ---------------------------------------------------------------- public ticket tracking


@router.get("/support-requests/{request_id}/track/", response_model=SupportRequestTrackOut)
async def track_support_request(request_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db_session)):
    ticket = (await db.execute(select(SupportRequest).where(SupportRequest.id == request_id))).scalar_one_or_none()
    supplied_token = request.headers.get("X-Ticket-Token", "")
    supplied_hash = hashlib.sha256(supplied_token.encode("utf-8")).hexdigest()
    if ticket is None or not ticket.tracking_token_hash or not hmac.compare_digest(ticket.tracking_token_hash, supplied_hash):
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return SupportRequestTrackOut(
        id=str(ticket.id), category=_CATEGORY_LABELS.get(ticket.category, ticket.category), subject=ticket.subject,
        status=ticket.status, created_at=ticket.created_at, updated_at=ticket.updated_at,
    )


# ---------------------------------------------------------------- website live chat (anonymous)


@router.post(
    "/live-chat/", response_model=LiveChatStartOut, status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(shared_ip_rate_limit(scope="support", limit=10, window_seconds=3600))],
)
async def start_live_chat(body: LiveChatStartIn, request: Request, db: AsyncSession = Depends(get_db_session)):
    try:
        await check_captcha_and_turnstile(db, body.captcha_id, body.captcha, body.turnstile_token, _client_ip(request))
    except CaptchaError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"captcha": [str(exc)]})

    access_token = secrets.token_urlsafe(32)
    ticket = SupportRequest(
        name=body.name, email=body.email, phone=body.phone, role="guest", category="contact",
        subject="Website live chat", message=body.message,
        chat_token_hash=hashlib.sha256(access_token.encode("utf-8")).hexdigest(),
    )
    db.add(ticket)
    await db.flush()
    db.add(SupportMessage(
        conversation_id=ticket.id, sender_type="staff", sender_name="Oshitech Assistant",
        body=automated_support_reply(body.message),
    ))
    await db.commit()
    return LiveChatStartOut(id=str(ticket.id), access_token=access_token, messages=await _support_thread(db, ticket))


class LiveChatExpired(ApiError):
    def __init__(self):
        super().__init__(status.HTTP_410_GONE, "This chat has expired. Start a new chat.")


class LiveChatClosed(ApiError):
    def __init__(self):
        super().__init__(status.HTTP_409_CONFLICT, "Reopen this chat before sending a message.")


async def _get_live_chat_conversation(db: AsyncSession, request: Request, request_id: uuid.UUID) -> SupportRequest:
    ticket = (await db.execute(select(SupportRequest).where(SupportRequest.id == request_id))).scalar_one_or_none()
    if ticket is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    access_token = request.headers.get("X-Chat-Token", "")
    token_hash = hashlib.sha256(access_token.encode("utf-8")).hexdigest()
    if not ticket.chat_token_hash or not hmac.compare_digest(ticket.chat_token_hash, token_hash):
        raise ApiError(status.HTTP_403_FORBIDDEN, "A valid chat access token is required.")
    if ticket.chat_closed_at and ticket.chat_closed_at <= datetime.now(timezone.utc) - timedelta(minutes=5):
        raise LiveChatExpired()
    return ticket


@router.get("/live-chat/{request_id}/messages/")
async def get_live_chat_messages(request_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db_session)):
    ticket = await _get_live_chat_conversation(db, request, request_id)
    return await _support_thread(db, ticket)


@router.post(
    "/live-chat/{request_id}/messages/", response_model=SupportMessageOut, status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(shared_ip_rate_limit(scope="live_chat_message", limit=30, window_seconds=60))],
)
async def post_live_chat_message(request_id: uuid.UUID, body: SupportMessageCreateIn, request: Request, db: AsyncSession = Depends(get_db_session)):
    ticket = await _get_live_chat_conversation(db, request, request_id)
    if ticket.chat_closed_at:
        raise LiveChatClosed()
    now = datetime.now(timezone.utc)
    message = SupportMessage(conversation_id=ticket.id, sender_type="visitor", sender_name=ticket.name or "Visitor", body=body.body, created_at=now)
    db.add(message)
    # 1 µs later so the auto-reply always sorts after the visitor's message.
    db.add(SupportMessage(
        conversation_id=ticket.id, sender_type="staff", sender_name="Oshitech Assistant",
        body=automated_support_reply(body.body), created_at=now + timedelta(microseconds=1),
    ))
    ticket.status = "open"
    await db.commit()
    return SupportMessageOut.model_validate(message)


@router.post(
    "/live-chat/{request_id}/close/", status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(shared_ip_rate_limit(scope="live_chat_message", limit=30, window_seconds=60))],
)
async def close_live_chat(request_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db_session)):
    ticket = await _get_live_chat_conversation(db, request, request_id)
    if ticket.chat_closed_at is None:
        now = datetime.now(timezone.utc)
        await db.execute(
            SupportRequest.__table__.update().where(SupportRequest.id == ticket.id, SupportRequest.chat_closed_at.is_(None))
            .values(chat_closed_at=now, updated_at=now)
        )
        await db.commit()
    return None


@router.post(
    "/live-chat/{request_id}/reopen/", status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(shared_ip_rate_limit(scope="live_chat_message", limit=30, window_seconds=60))],
)
async def reopen_live_chat(request_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db_session)):
    ticket = (
        await db.execute(select(SupportRequest).where(SupportRequest.id == request_id).with_for_update())
    ).scalar_one_or_none()
    if ticket is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    access_token = request.headers.get("X-Chat-Token", "")
    token_hash = hashlib.sha256(access_token.encode("utf-8")).hexdigest()
    if not ticket.chat_token_hash or not hmac.compare_digest(ticket.chat_token_hash, token_hash):
        raise ApiError(status.HTTP_403_FORBIDDEN, "A valid chat access token is required.")
    if ticket.chat_closed_at and ticket.chat_closed_at <= datetime.now(timezone.utc) - timedelta(minutes=5):
        raise LiveChatExpired()
    if ticket.chat_closed_at:
        ticket.chat_closed_at = None
    await db.commit()
    return None


@router.delete("/live-chat/{request_id}/messages/{message_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_live_chat_message(request_id: uuid.UUID, message_id: str, request: Request, db: AsyncSession = Depends(get_db_session)):
    ticket = await _get_live_chat_conversation(db, request, request_id)

    if message_id == f"initial-{ticket.id}":
        if ticket.message:
            ticket.message = ""
            await db.commit()
        return None

    try:
        message_uuid = uuid.UUID(message_id)
    except ValueError:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    message = (
        await db.execute(
            select(SupportMessage).where(
                SupportMessage.id == message_uuid, SupportMessage.conversation_id == ticket.id, SupportMessage.sender_type == "visitor",
            )
        )
    ).scalar_one_or_none()
    if message is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    await db.delete(message)
    await db.commit()
    return None


# ---------------------------------------------------------------- admin reply to a ticket


async def _get_admin_conversation(db: AsyncSession, current: AuthenticatedUser, request_id: uuid.UUID) -> SupportRequest:
    stmt = select(SupportRequest).where(SupportRequest.id == request_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(SupportRequest.school_id == current.user.school_id)
    ticket = (await db.execute(stmt)).scalar_one_or_none()
    if ticket is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return ticket


@router.get("/support-requests/{request_id}/messages/")
async def get_support_request_messages(
    request_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    ticket = await _get_admin_conversation(db, current, request_id)
    return await _support_thread(db, ticket)


@router.post("/support-requests/{request_id}/messages/", response_model=SupportMessageOut, status_code=status.HTTP_201_CREATED)
async def post_support_request_message(
    request_id: uuid.UUID, body: SupportMessageCreateIn,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    ticket = await _get_admin_conversation(db, current, request_id)
    message = SupportMessage(
        conversation_id=ticket.id, sender_type="staff", sender_name="Oshitech Support", sender_id=current.user.id, body=body.body,
    )
    db.add(message)
    ticket.status = "in_progress"
    await db.commit()
    return SupportMessageOut.model_validate(message)


@router.delete("/support-requests/{request_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_support_request(
    request_id: uuid.UUID, request: Request,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    """Port of Django SupportRequestDetailView.delete: admin deletes a ticket and its chat."""
    check_roles(current, ADMIN_ONLY)
    ticket = await _get_admin_conversation(db, current, request_id)
    changes = {"subject": ticket.subject, "email": ticket.email, "category": ticket.category}
    school_id, ticket_id = ticket.school_id, ticket.id
    # Django cascades in Python, so the DB FK has no ON DELETE CASCADE: remove messages first.
    await db.execute(sa_delete(SupportMessage).where(SupportMessage.conversation_id == ticket_id))
    await db.delete(ticket)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="SupportRequest", object_id=ticket_id, school_id=school_id, changes=changes)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/support-requests/{request_id}/", response_model=SupportRequestOut)
async def update_support_request_status(
    request_id: uuid.UUID, body: SupportRequestStatusIn,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    ticket = await _get_admin_conversation(db, current, request_id)
    ticket.status = body.status
    await db.commit()
    school_name = None
    if ticket.school_id:
        school_name = await db.scalar(select(School.name).where(School.id == ticket.school_id))
    return SupportRequestOut(
        id=str(ticket.id), name=ticket.name, phone=ticket.phone, email=ticket.email, role=ticket.role,
        school_name=school_name, category=ticket.category, subject=ticket.subject, message=ticket.message,
        status=ticket.status, created_at=ticket.created_at, updated_at=ticket.updated_at,
    )
