from django.db import transaction
from django.utils import timezone

from apps.core.models import CommunicationMessage, CommunicationRecipient, StudentParentNotification
from apps.core.roles import Role
from apps.students.models import ParentStudentLink


def audience_users(message):
    school = message.school_id
    users = []
    if message.audience in (CommunicationMessage.Audience.PARENTS, CommunicationMessage.Audience.ALL):
        links = ParentStudentLink.objects.filter(school_id=school, is_active=True, parent__is_active=True)
        if message.class_level:
            links = links.filter(student__class_level=message.class_level)
        users.extend(links.values_list("parent_id", flat=True).distinct())
    if message.audience in (CommunicationMessage.Audience.TEACHERS, CommunicationMessage.Audience.ALL):
        users.extend(
            message.sender.__class__.objects.filter(school_id=school, role=Role.TEACHER, is_active=True).values_list("id", flat=True)
        )
    return set(users)


@transaction.atomic
def deliver_communication(message):
    if message.delivered_at:
        return 0
    user_ids = audience_users(message)
    recipients = [CommunicationRecipient(message=message, user_id=user_id) for user_id in user_ids]
    CommunicationRecipient.objects.bulk_create(recipients, ignore_conflicts=True)
    rows = []
    for user_id in user_ids:
        rows.append(StudentParentNotification(
            user_id=user_id, school_id=message.school_id,
            event_key=f"communication:{message.pk}", kind="communication",
            title=message.title, body=message.body[:500], href="/communication",
            email_sent_at=timezone.now() if not message.send_email else None,
        ))
    StudentParentNotification.objects.bulk_create(rows, ignore_conflicts=True)
    CommunicationMessage.objects.filter(pk=message.pk, delivered_at__isnull=True).update(delivered_at=timezone.now())
    return len(user_ids)
