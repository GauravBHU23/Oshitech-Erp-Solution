"""Port of backend/apps/core/communication.py's audience_users/deliver_communication."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.core.models import CommunicationMessage, CommunicationRecipient, StudentParentNotification
from app.core.roles import Role
from app.students.models import ParentStudentLink, Student


async def audience_users(db: AsyncSession, message: CommunicationMessage) -> set:
    school_id = message.school_id
    users: set = set()
    if message.audience in ("parents", "all"):
        stmt = (
            select(ParentStudentLink.parent_id)
            .join(User, User.id == ParentStudentLink.parent_id)
            .join(Student, Student.id == ParentStudentLink.student_id)
            .where(
                ParentStudentLink.school_id == school_id, ParentStudentLink.is_active.is_(True), User.is_active.is_(True),
            )
            .distinct()
        )
        if message.class_level:
            stmt = stmt.where(Student.class_level == message.class_level)
        users.update((await db.execute(stmt)).scalars().all())
    if message.audience in ("teachers", "all"):
        teacher_ids = (
            await db.execute(select(User.id).where(User.school_id == school_id, User.role == Role.TEACHER.value, User.is_active.is_(True)))
        ).scalars().all()
        users.update(teacher_ids)
    return users


async def deliver_communication(db: AsyncSession, message: CommunicationMessage) -> int:
    if message.delivered_at:
        return 0
    user_ids = await audience_users(db, message)
    now = datetime.now(timezone.utc)
    if user_ids:
        recipient_rows = [{"message_id": message.id, "user_id": user_id} for user_id in user_ids]
        await db.execute(pg_insert(CommunicationRecipient).values(recipient_rows).on_conflict_do_nothing(index_elements=["message_id", "user_id"]))

        notification_rows = [
            {
                "user_id": user_id, "school_id": message.school_id,
                "event_key": f"communication:{message.id}", "kind": "communication",
                "title": message.title, "body": message.body[:500], "href": "/communication",
                "email_sent_at": None if message.send_email else now,
            }
            for user_id in user_ids
        ]
        await db.execute(pg_insert(StudentParentNotification).values(notification_rows).on_conflict_do_nothing(index_elements=["user_id", "event_key"]))

    message.delivered_at = now
    await db.commit()
    return len(user_ids)
