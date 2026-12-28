import io
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase

from apps.core.models import WebsiteFeedback
from apps.core.roles import Role
from apps.schools.models import School

CAPTCHA = "apps.stre.security.check_captcha_and_turnstile"


class WebsiteFeedbackTests(APITestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.super_admin = User.objects.create_user(email="sa-feedback@example.com", password="Pass@12345", role=Role.SUPER_ADMIN)
        school = School.objects.create(name="Feedback School", code="FDB001")
        self.school_admin = User.objects.create_user(email="admin-feedback@example.com", password="Pass@12345", role=Role.SCHOOL_ADMIN, school=school)

    def _post(self, **data):
        body = {"name": "Asha Verma", "designation": "Parent, Varanasi", "rating": 5,
                "message": "Very easy to check results and notices.", "captcha_id": "x", "captcha": "ABCDE", "turnstile_token": "t"}
        body.update(data)
        return self.client.post("/api/v1/website-feedback/", body, format="json")

    def test_public_feedback_is_published_and_listed_with_average(self):
        with patch(CAPTCHA) as check:
            self.assertEqual(self._post().status_code, 201)
            self.assertEqual(self._post(name="Ravi", rating=4, designation="").status_code, 201)
        check.assert_called()
        response = self.client.get("/api/v1/website-feedback/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(response.data["average"], 4.5)
        self.assertEqual({row["name"] for row in response.data["results"]}, {"Asha Verma", "Ravi"})

    def test_validation_rejects_bad_rating_and_short_message(self):
        with patch(CAPTCHA):
            response = self._post(rating=6, message="short")
        self.assertEqual(response.status_code, 400)
        self.assertIn("rating", response.data)
        self.assertIn("message", response.data)
        self.assertFalse(WebsiteFeedback.objects.exists())

    def test_photo_upload_is_returned_and_hidden_photo_is_not_public(self):
        stream = io.BytesIO()
        Image.new("RGB", (2, 2), (80, 90, 200)).save(stream, format="PNG")
        png = stream.getvalue()
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            body = {"name": "Asha Verma", "designation": "Parent", "rating": 5,
                    "message": "Very easy to check results and notices.", "captcha_id": "x",
                    "captcha": "ABCDE", "turnstile_token": "t",
                    "photo": SimpleUploadedFile("portrait.png", png, content_type="image/png")}
            with patch(CAPTCHA):
                response = self.client.post("/api/v1/website-feedback/", body, format="multipart")
            self.assertEqual(response.status_code, 201, response.data)
            self.assertTrue(response.data["photo_url"])

            item = WebsiteFeedback.objects.get()
            self.assertTrue(item.photo.storage.exists(item.photo.name))

            def close_and_respond(file_obj, content_type):
                file_obj.close()
                from rest_framework.response import Response
                return Response({"served": True}, content_type=content_type)

            with patch("apps.core.feedback.FileResponse", side_effect=close_and_respond):
                image = self.client.get(response.data["photo_url"].split("?")[0])
            self.assertEqual(image.status_code, 200)
            self.assertEqual(image["Content-Type"], "image/png")

            item.is_published = False
            item.save(update_fields=["is_published", "updated_at"])
            self.assertEqual(self.client.get(response.data["photo_url"].split("?")[0]).status_code, 404)

    def test_hidden_feedback_is_not_public_and_only_super_admin_manages(self):
        item = WebsiteFeedback.objects.create(name="Spam", rating=1, message="buy cheap things now")
        self.client.force_authenticate(self.school_admin)
        self.assertEqual(self.client.patch(f"/api/v1/manage/website-feedback/{item.pk}/", {"is_published": False}, format="json").status_code, 403)
        self.client.force_authenticate(self.super_admin)
        self.assertEqual(self.client.patch(f"/api/v1/manage/website-feedback/{item.pk}/", {"is_published": False}, format="json").status_code, 200)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/v1/website-feedback/").data["count"], 0)
        self.client.force_authenticate(self.super_admin)
        self.assertEqual(len(self.client.get("/api/v1/manage/website-feedback/").data), 1)
        self.assertEqual(self.client.delete(f"/api/v1/manage/website-feedback/{item.pk}/").status_code, 204)
        self.assertFalse(WebsiteFeedback.objects.exists())
