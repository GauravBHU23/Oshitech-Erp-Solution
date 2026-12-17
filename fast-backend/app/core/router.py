"""Port of backend/apps/core/views.py's ScheduledReportViewSet, CommunicationHubView,
and CommunicationReadView."""
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.core.communication import deliver_communication
from app.core.crud_base import tenant_router
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.models import CommunicationMessage, CommunicationRecipient, ScheduledReport, StudentParentNotification
from app.core.roles import ADMIN_ONLY, Role
from app.core.schemas import (
    CommunicationCreateIn,
    CommunicationHubOut,
    CommunicationMessageOut,
    CommunicationReadOut,
    ScheduledReportCreate,
    ScheduledReportOut,
    ScheduledReportUpdate,
)

scheduled_report_router = tenant_router(
    prefix="/scheduled-reports", tag="scheduled-reports", model=ScheduledReport,
    read_schema=ScheduledReportOut, create_schema=ScheduledReportCreate, update_schema=ScheduledReportUpdate,
    read_roles=ADMIN_ONLY, write_roles=ADMIN_ONLY,
    order_by=ScheduledReport.next_run_at,
)

communication_router = APIRouter(tags=["communication"])

_ALLOWED_ROLES = {Role.PARENT.value, Role.TEACHER.value, Role.SCHOOL_ADMIN.value}


def _row(message: CommunicationMessage, sender_name: str, recipient: CommunicationRecipient | None = None) -> CommunicationMessageOut:
    return CommunicationMessageOut(
        id=str(message.id), title=message.title, body=message.body,
        audience=message.audience, class_level=message.class_level,
        publish_at=message.publish_at.isoformat(),
        sender_name=sender_name, send_email=message.send_email,
        is_read=bool(recipient and recipient.read_at),
        delivered=bool(message.delivered_at),
    )


@communication_router.get("/communication/", response_model=CommunicationHubOut)
async def communication_hub(current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    if current.user.role not in _ALLOWED_ROLES or not current.user.school_id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "Communication is available to school accounts only.")
    if current.user.role in (Role.PARENT.value, Role.TEACHER.value):
        rows = (
            await db.execute(
                select(CommunicationRecipient, CommunicationMessage, User)
                .join(CommunicationMessage, CommunicationMessage.id == CommunicationRecipient.message_id)
                .join(User, User.id == CommunicationMessage.sender_id)
                .where(
                    CommunicationRecipient.user_id == current.user.id,
                    CommunicationMessage.school_id == current.user.school_id,
                    CommunicationMessage.delivered_at.is_not(None),
                )
                .limit(100)
            )
        ).all()
        items = [_row(message, (f"{sender.first_name} {sender.last_name}".strip() or sender.email), recipient) for recipient, message, sender in rows]
        unread_count = sum(1 for recipient, _, _ in rows if not recipient.read_at)
        return CommunicationHubOut(items=items, unread_count=unread_count)

    rows = (
        await db.execute(
            select(CommunicationMessage, User)
            .join(User, User.id == CommunicationMessage.sender_id)
            .where(CommunicationMessage.school_id == current.user.school_id, CommunicationMessage.sender_id == current.user.id)
            .limit(100)
        )
    ).all()
    items = [_row(message, (f"{sender.first_name} {sender.last_name}".strip() or sender.email)) for message, sender in rows]
    return CommunicationHubOut(items=items, unread_count=0)


@communication_router.post("/communication/", response_model=CommunicationMessageOut, status_code=status.HTTP_201_CREATED)
async def publish_communication(body: CommunicationCreateIn, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    if current.user.role not in (Role.SCHOOL_ADMIN.value, Role.TEACHER.value) or not current.user.school_id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "Only school staff can publish announcements.")
    title, text_body = body.title.strip(), body.body.strip()
    if not title:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"title": "Title is required and must be 200 characters or fewer."})
    if not text_body:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"body": "Message is required and must be 5000 characters or fewer."})
    if current.user.role == Role.TEACHER.value and body.audience != "parents":
        raise ApiError(status.HTTP_403_FORBIDDEN, "Teachers can send announcements to parents only.")
    now = datetime.now(timezone.utc)
    publish_at = body.publish_at or now
    if publish_at < now - timedelta(minutes=1):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"publish_at": "Publish time cannot be in the past."})

    message = CommunicationMessage(
        school_id=current.user.school_id, sender_id=current.user.id, title=title, body=text_body,
        audience=body.audience, class_level=body.class_level, publish_at=publish_at, send_email=body.send_email,
    )
    db.add(message)
    await db.flush()
    if publish_at <= now:
        await deliver_communication(db, message)
    else:
        await db.commit()
    sender_name = f"{current.user.first_name} {current.user.last_name}".strip() or current.user.email
    return _row(message, sender_name)


@communication_router.post("/communication/{message_id}/read/", response_model=CommunicationReadOut)
async def mark_communication_read(message_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    recipient = (
        await db.execute(
            select(CommunicationRecipient)
            .join(CommunicationMessage, CommunicationMessage.id == CommunicationRecipient.message_id)
            .where(CommunicationRecipient.message_id == message_id, CommunicationRecipient.user_id == current.user.id, CommunicationMessage.school_id == current.user.school_id)
        )
    ).scalar_one_or_none()
    if recipient is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if not recipient.read_at:
        recipient.read_at = datetime.now(timezone.utc)
    await db.execute(
        StudentParentNotification.__table__.update()
        .where(StudentParentNotification.user_id == current.user.id, StudentParentNotification.event_key == f"communication:{message_id}", StudentParentNotification.read_at.is_(None))
        .values(read_at=datetime.now(timezone.utc))
    )
    await db.commit()
    return CommunicationReadOut(marked_read=True)
