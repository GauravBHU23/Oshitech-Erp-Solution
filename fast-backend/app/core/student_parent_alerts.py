"""Port of backend/apps/core/student_parent_alerts.py — creates deduplicated,
durable in-app alert rows for students and their linked parents. Email/mobile
delivery is a separate background-worker concern (out of scope)."""
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.core.models import StudentParentNotification
from app.core.roles import Role
from app.students.models import ParentStudentLink, Student


async def notify_student_parent_events(db: AsyncSession, events: list[dict]) -> int:
    """Create deduplicated alerts for many source events using bounded queries."""
    valid_events = [e for e in events if e.get("school_id") and e.get("student_ids") and e.get("event_key")]
    if not valid_events:
        return 0

    all_student_ids = {sid for e in valid_events for sid in e["student_ids"]}
    school_ids = {e["school_id"] for e in valid_events}

    student_rows = (await db.execute(
        select(Student.id, Student.school_id, Student.user_id)
        .join(User, User.id == Student.user_id)
        .where(
            Student.school_id.in_(school_ids), Student.id.in_(all_student_ids), Student.is_active.is_(True),
            User.is_active.is_(True), User.role == Role.STUDENT.value,
        )
    )).all()
    student_users = {row.id: row.user_id for row in student_rows}
    student_schools = {row.id: row.school_id for row in student_rows}

    link_rows = (await db.execute(
        select(ParentStudentLink.student_id, ParentStudentLink.parent_id, ParentStudentLink.school_id)
        .join(User, User.id == ParentStudentLink.parent_id)
        .where(
            ParentStudentLink.school_id.in_(school_ids), ParentStudentLink.student_id.in_(all_student_ids),
            ParentStudentLink.is_active.is_(True), User.is_active.is_(True), User.role == Role.PARENT.value,
            User.school_id == ParentStudentLink.school_id,
        )
    )).all()
    parents_by_student: dict = {}
    for student_id, parent_id, school_id in link_rows:
        if student_schools.get(student_id) == school_id:
            parents_by_student.setdefault(student_id, set()).add(parent_id)

    rows = []
    for event in valid_events:
        school_id = event["school_id"]
        student_ids = {sid for sid in event["student_ids"] if student_schools.get(sid) == school_id}
        recipients: dict[object, str] = {}
        if event.get("include_students", True):
            for sid in student_ids:
                if sid in student_users:
                    recipients[student_users[sid]] = Role.STUDENT.value
        if event.get("include_parents", True):
            for sid in student_ids:
                for parent_id in parents_by_student.get(sid, set()):
                    recipients[parent_id] = Role.PARENT.value
        for recipient_id, role in recipients.items():
            rows.append({
                "user_id": recipient_id, "school_id": school_id, "event_key": event["event_key"],
                "kind": str(event.get("kind", "notice"))[:20], "title": str(event.get("title", "School update"))[:200],
                "body": str(event.get("body", ""))[:500],
                "href": "/parent-dashboard" if role == Role.PARENT.value else "/dashboard",
            })

    if not rows:
        return 0
    stmt = pg_insert(StudentParentNotification).values(rows).on_conflict_do_nothing(index_elements=["user_id", "event_key"])
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount or 0


async def notify_student_parent_group(
    db: AsyncSession, *, school_id, student_ids, event_key: str, kind: str, title: str, body: str,
    include_students: bool = True, include_parents: bool = True,
) -> int:
    return await notify_student_parent_events(db, [{
        "school_id": school_id, "student_ids": list(student_ids), "event_key": event_key, "kind": kind,
        "title": title, "body": body, "include_students": include_students, "include_parents": include_parents,
    }])


async def notify_absence_batch(db: AsyncSession, absences: list[tuple]) -> int:
    """absences: list of (student_row, user_row, day) tuples — caller already has
    both rows loaded, same as Django's `student.user.get_full_name()` access."""
    events = []
    for student, user, day in absences:
        name = f"{user.first_name} {user.last_name}".strip() or "Your student"
        events.append({
            "school_id": student.school_id, "student_ids": [student.id],
            "event_key": f"attendance:{student.id}:{day.isoformat()}", "kind": "attendance",
            "title": "Attendance marked absent", "body": f"{name} was marked absent on {day:%d %b %Y}.",
        })
    return await notify_student_parent_events(db, events)
