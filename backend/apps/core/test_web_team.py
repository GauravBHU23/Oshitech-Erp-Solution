import tempfile

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

from apps.core.models import AuditLog, WebTeamMember
from apps.core.roles import Role
from apps.core.test_mentors import png_file
from apps.schools.models import School


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class WebTeamTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.super_admin = User.objects.create_user(email="sa-webteam@example.com", password="Pass@12345", role=Role.SUPER_ADMIN)
        school = School.objects.create(name="Web Team School", code="WBT001")
        self.school_admin = User.objects.create_user(email="admin-webteam@example.com", password="Pass@12345", role=Role.SCHOOL_ADMIN, school=school)

    def test_super_admin_adds_member_and_it_appears_publicly(self):
        self.client.force_authenticate(self.super_admin)
        response = self.client.post("/api/v1/manage/web-team/", {
            "name": " Asha Rao ", "role": "Frontend Developer", "group": "developer", "skills": "React, Next.js",
            "github_url": "https://github.com/example", "photo": png_file(),
        }, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["name"], "Asha Rao")
        self.assertTrue(response.data["photo_url"])
        self.assertTrue(AuditLog.objects.filter(action="web_team_member_created").exists())

        self.client.force_authenticate(None)
        public = self.client.get("/api/v1/web-team/")
        self.assertEqual(public.status_code, 200)
        self.assertEqual([row["name"] for row in public.data["results"]], ["Asha Rao"])
        self.assertEqual(public.data["results"][0]["group"], "developer")
        photo = self.client.get(public.data["results"][0]["photo_url"].split("?")[0])
        self.assertEqual(photo.status_code, 200)

    def test_hidden_members_are_not_public(self):
        member = WebTeamMember.objects.create(name="Hidden Person", is_published=False)
        self.assertEqual(self.client.get("/api/v1/web-team/").data["results"], [])
        self.assertEqual(self.client.get(f"/api/v1/web-team/{member.pk}/photo/").status_code, 404)

    def test_only_super_admin_can_manage(self):
        self.client.force_authenticate(self.school_admin)
        self.assertEqual(self.client.get("/api/v1/manage/web-team/").status_code, 403)
        self.assertEqual(self.client.post("/api/v1/manage/web-team/", {"name": "X Y"}, format="json").status_code, 403)
        self.client.force_authenticate(None)
        self.assertIn(self.client.get("/api/v1/manage/web-team/").status_code, (401, 403))

    def test_invalid_group_and_short_name_rejected(self):
        self.client.force_authenticate(self.super_admin)
        response = self.client.post("/api/v1/manage/web-team/", {"name": "A", "group": "boss"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("name", response.data)
        self.assertIn("group", response.data)
