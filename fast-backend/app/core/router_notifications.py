"""Port of backend/apps/core/student_notifications.py's StudentParentNotificationsView."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.models import StudentParentNotification
from app.core.roles import Role
from app.core.schemas_notifications import NotificationListOut, NotificationMarkReadIn, NotificationMarkReadOut

router = APIRouter(tags=["notifications"])


def _require_student_or_parent(current: AuthenticatedUser) -> None:
    if current.user.role not in (Role.STUDENT.value, Role.PARENT.value):
        raise ApiError(status.HTTP_403_FORBIDDEN, "Notifications are available to student and parent accounts.")


@router.get("/notifications/", response_model=NotificationListOut)
async def list_notifications(current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_student_or_parent(current)
    if not current.user.school_id:
        return NotificationListOut(items=[], unread_count=0)

    rows = (
        await db.execute(
            select(StudentParentNotification)
            .where(StudentParentNotification.user_id == current.user.id, StudentParentNotification.school_id == current.user.school_id)
            .order_by(StudentParentNotification.created_at.desc())
            .limit(100)
        )
    ).scalars().all()
    unread_count = (
        await db.execute(
            select(func.count()).select_from(StudentParentNotification).where(
                StudentParentNotification.user_id == current.user.id, StudentParentNotification.school_id == current.user.school_id,
                StudentParentNotification.read_at.is_(None),
            )
        )
    ).scalar_one()
    items = [
        {
            "key": row.event_key, "kind": row.kind, "title": row.title, "body": row.body,
            "created_at": row.created_at.isoformat(), "href": row.href, "is_read": row.read_at is not None,
        }
        for row in rows
    ]
    return NotificationListOut(items=items, unread_count=unread_count)


@router.post("/notifications/", response_model=NotificationMarkReadOut)
async def mark_notifications_read(
    body: NotificationMarkReadIn, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_student_or_parent(current)
    if not current.user.school_id or not body.keys:
        return NotificationMarkReadOut(marked_read=0)

    result = await db.execute(
        StudentParentNotification.__table__.update()
        .where(
            StudentParentNotification.user_id == current.user.id, StudentParentNotification.school_id == current.user.school_id,
            StudentParentNotification.event_key.in_(set(body.keys)), StudentParentNotification.read_at.is_(None),
        )
        .values(read_at=datetime.now(timezone.utc))
    )
    await db.commit()
    return NotificationMarkReadOut(marked_read=result.rowcount)
