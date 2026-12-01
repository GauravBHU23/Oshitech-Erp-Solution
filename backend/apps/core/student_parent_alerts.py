from django.db.models import F

from apps.core.models import StudentParentNotification
from apps.core.roles import Role
from apps.students.models import ParentStudentLink, Student


def notify_student_parent_events(events):
    """Create deduplicated alerts for many source events using bounded queries."""
    valid_events = [event for event in events if event.get("school_id") and event.get("student_ids") and event.get("event_key")]
    if not valid_events:
        return 0
    all_student_ids = {student_id for event in valid_events for student_id in event["student_ids"]}
    school_ids = {event["school_id"] for event in valid_events}
    students = list(Student.objects.filter(
        school_id__in=school_ids,
        pk__in=all_student_ids,
        is_active=True,
        user__is_active=True,
        user__role=Role.STUDENT,
    ).values("id", "school_id", "user_id"))
    student_users = {row["id"]: row["user_id"] for row in students}
    student_schools = {row["id"]: row["school_id"] for row in students}
    links = ParentStudentLink.objects.filter(
        school_id__in=school_ids,
        student_id__in=all_student_ids,
        is_active=True,
        parent__is_active=True,
        parent__role=Role.PARENT,
        parent__school_id=F("school_id"),
    ).values_list("student_id", "parent_id", "school_id")
    parents_by_student = {}
    for student_id, parent_id, school_id in links:
        if student_schools.get(student_id) == school_id:
            parents_by_student.setdefault(student_id, set()).add(parent_id)

    rows = []
    for event in valid_events:
        school_id = event["school_id"]
        student_ids = {
            student_id for student_id in event["student_ids"]
            if student_schools.get(student_id) == school_id
        }
        recipients = set()
        if event.get("include_students", True):
            recipients.update(student_users[student_id] for student_id in student_ids)
        if event.get("include_parents", True):
            for student_id in student_ids:
                recipients.update(parents_by_student.get(student_id, set()))
        for recipient_id in recipients:
            role = Role.PARENT if any(recipient_id in parents_by_student.get(student_id, set()) for student_id in student_ids) else Role.STUDENT
            rows.append(StudentParentNotification(
                user_id=recipient_id,
                school_id=school_id,
                event_key=event["event_key"],
                kind=str(event.get("kind", "notice"))[:20],
                title=str(event.get("title", "School update"))[:200],
                body=str(event.get("body", ""))[:500],
                href="/parent-dashboard" if role == Role.PARENT else "/dashboard",
            ))
    created = StudentParentNotification.objects.bulk_create(rows, ignore_conflicts=True, batch_size=500)
    return len(created)


def notify_student_parent_group(*, school_id, student_ids, event_key, kind, title, body, include_students=True, include_parents=True):
    return notify_student_parent_events([{
        "school_id": school_id,
        "student_ids": list(student_ids),
        "event_key": event_key,
        "kind": kind,
        "title": title,
        "body": body,
        "include_students": include_students,
        "include_parents": include_parents,
    }])


def notify_absence_batch(absences):
    events = []
    for student, day in absences:
        name = student.user.get_full_name() or "Your student"
        events.append({
            "school_id": student.school_id,
            "student_ids": [student.pk],
            "event_key": f"attendance:{student.pk}:{day.isoformat()}",
            "kind": "attendance",
            "title": "Attendance marked absent",
            "body": f"{name} was marked absent on {day:%d %b %Y}.",
        })
    return notify_student_parent_events(events)
