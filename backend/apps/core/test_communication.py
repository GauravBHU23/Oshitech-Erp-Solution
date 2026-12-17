import datetime

from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.core.models import CommunicationMessage, CommunicationRecipient, StudentParentNotification
from apps.core.roles import Role
from apps.core.tasks import deliver_scheduled_communications
from apps.core.tests import PW, User, make_school
from apps.students.models import ParentStudentLink
from apps.students.tests import make_student, make_teacher


class CommunicationHubTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.school = make_school("communication")
        self.student = make_student(self.school, 1)
        self.teacher = make_teacher(self.school, 1)
        self.parent = User.objects.create_user(email="communication-parent@example.com", password=PW, role=Role.PARENT, school=self.school["school"])
        ParentStudentLink.objects.create(school=self.school["school"], parent=self.parent, student=self.student)

    def test_admin_message_is_delivered_to_linked_parent_and_read_state_is_scoped(self):
        self.client.force_authenticate(self.school["admin"])
        response = self.client.post("/api/v1/communication/", {"title": "PTM update", "body": "Meeting starts at 10.", "audience": "parents", "class_level": "10", "send_email": False}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        message = CommunicationMessage.objects.get(pk=response.data["id"])
        recipient = CommunicationRecipient.objects.get(message=message, user=self.parent)
        self.assertTrue(StudentParentNotification.objects.filter(user=self.parent, event_key=f"communication:{message.pk}").exists())
        self.client.force_authenticate(self.parent)
        feed = self.client.get("/api/v1/communication/")
        self.assertEqual(feed.status_code, 200)
        self.assertEqual(feed.data["unread_count"], 1)
        self.assertEqual(self.client.post(f"/api/v1/communication/{message.pk}/read/", {}, format="json").status_code, 200)
        self.assertIsNotNone(CommunicationRecipient.objects.get(pk=recipient.pk).read_at)
        self.assertEqual(self.client.get("/api/v1/communication/").data["unread_count"], 0)

    def test_teacher_can_only_message_parents_and_future_messages_are_not_delivered(self):
        self.client.force_authenticate(self.teacher.user)
        future = (timezone.now() + datetime.timedelta(hours=2)).isoformat()
        response = self.client.post("/api/v1/communication/", {"title": "Homework help", "body": "Bring your notebook.", "audience": "teachers", "publish_at": future}, format="json")
        self.assertEqual(response.status_code, 403)
        response = self.client.post("/api/v1/communication/", {"title": "Homework help", "body": "Bring your notebook.", "audience": "parents", "publish_at": future}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(CommunicationRecipient.objects.exists())
        message = CommunicationMessage.objects.get(pk=response.data["id"])
        message.publish_at = timezone.now() - datetime.timedelta(minutes=1)
        message.save(update_fields=["publish_at"])
        deliver_scheduled_communications()
        self.assertTrue(CommunicationRecipient.objects.filter(message=message, user=self.parent).exists())
