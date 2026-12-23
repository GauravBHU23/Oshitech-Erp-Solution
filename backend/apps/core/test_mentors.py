import io
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase

from apps.core.models import AuditLog, Mentor
from apps.core.roles import Role
from apps.schools.models import School


def png_file(name="m.png"):
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), "red").save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class MentorTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.super_admin = User.objects.create_user(email="sa-mentor@example.com", password="Pass@12345", role=Role.SUPER_ADMIN)
        school = School.objects.create(name="Mentor School", code="MNT001")
        self.school_admin = User.objects.create_user(email="admin-mentor@example.com", password="Pass@12345", role=Role.SCHOOL_ADMIN, school=school)

    def test_super_admin_adds_mentor_with_photo_and_it_appears_publicly(self):
        self.client.force_authenticate(self.super_admin)
        response = self.client.post("/api/v1/manage/mentors/", {
            "name": "  Dr. Asha Rao ", "designation": "Professor", "organization": "IIT (BHU)",
            "domain": "Physics", "experience_years": 12, "bio": "Guides STRE students.", "photo": png_file(),
        }, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["name"], "Dr. Asha Rao")
        self.assertTrue(response.data["photo_url"])
        self.assertTrue(AuditLog.objects.filter(action="mentor_created").exists())

        self.client.force_authenticate(None)
        public = self.client.get("/api/v1/mentors/")
        self.assertEqual(public.status_code, 200)
        self.assertEqual([row["name"] for row in public.data["results"]], ["Dr. Asha Rao"])
        photo = self.client.get(public.data["results"][0]["photo_url"])
        self.assertEqual(photo.status_code, 200)
        self.assertEqual(photo["Content-Type"], "image/png")

    def test_hidden_mentor_is_not_public(self):
        mentor = Mentor.objects.create(name="Hidden Mentor", is_published=False)
        self.assertEqual(self.client.get("/api/v1/mentors/").data["results"], [])
        self.assertEqual(self.client.get(f"/api/v1/mentors/{mentor.pk}/photo/").status_code, 404)

    def test_only_super_admin_can_manage(self):
        self.assertIn(self.client.get("/api/v1/manage/mentors/").status_code, (401, 403))
        self.client.force_authenticate(self.school_admin)
        self.assertEqual(self.client.post("/api/v1/manage/mentors/", {"name": "X Y"}).status_code, 403)

    def test_edit_hide_and_delete(self):
        self.client.force_authenticate(self.super_admin)
        mentor = Mentor.objects.create(name="Old Name")
        response = self.client.patch(f"/api/v1/manage/mentors/{mentor.pk}/", {"name": "New Name", "is_published": False}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        mentor.refresh_from_db()
        self.assertEqual((mentor.name, mentor.is_published), ("New Name", False))
        self.assertEqual(self.client.delete(f"/api/v1/manage/mentors/{mentor.pk}/").status_code, 204)
        self.assertFalse(Mentor.objects.exists())

    def test_rejects_non_image_photo(self):
        self.client.force_authenticate(self.super_admin)
        bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
        response = self.client.post("/api/v1/manage/mentors/", {"name": "Bad Photo", "photo": bad}, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertIn("photo", response.data)
