import io
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from PIL import Image

from app.core.errors import ApiError
from app.core.models import Mentor
from app.core.roles import Role
from app.core.router_mentors import _apply, require_super_admin
from app.main import app


class _Upload:
    def __init__(self, content, filename="m.png"):
        self._content, self.filename = content, filename

    async def read(self):
        return self._content


def _png():
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), "red").save(buffer, "PNG")
    return buffer.getvalue()


def _blank():
    return Mentor(name="", designation="", organization="", domain="", bio="", photo="", linkedin_url="", experience_years=0, display_order=0)


class MentorRouterTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_super_admin_passes(self):
        await require_super_admin(SimpleNamespace(user=SimpleNamespace(role=Role.SUPER_ADMIN.value)))
        with self.assertRaises(HTTPException):
            await require_super_admin(SimpleNamespace(user=SimpleNamespace(role=Role.SCHOOL_ADMIN.value)))

    async def test_create_trims_name_defaults_published_and_saves_photo(self):
        with tempfile.TemporaryDirectory() as media, patch("app.core.router_mentors.get_settings", return_value=SimpleNamespace(media_root=media)):
            mentor = _blank()
            await _apply(mentor, {"name": "  Dr. Asha Rao ", "experience_years": "12", "photo": _Upload(_png())}, creating=True)
            self.assertEqual(mentor.name, "Dr. Asha Rao")
            self.assertTrue(mentor.is_published)
            self.assertEqual(mentor.experience_years, 12)
            self.assertTrue(mentor.photo.startswith("mentors/") and mentor.photo.endswith(".png"))

    async def test_rejects_short_name_and_bad_image(self):
        with self.assertRaises(ApiError):
            await _apply(_blank(), {"name": "A"}, creating=True)
        with self.assertRaises(ApiError):
            await _apply(_blank(), {"name": "Good Name", "photo": _Upload(b"not an image")}, creating=True)

    async def test_patch_can_hide_without_touching_name(self):
        mentor = _blank()
        mentor.name, mentor.is_published = "Kept", True
        await _apply(mentor, {"is_published": "false"}, creating=False)
        self.assertEqual((mentor.name, mentor.is_published), ("Kept", False))

    def test_routes_registered(self):
        schema = app.openapi()
        paths = set(schema["paths"])
        self.assertTrue({"/api/v1/mentors/", "/api/v1/mentors/{mentor_id}/photo/", "/api/v1/manage/mentors/", "/api/v1/manage/mentors/{mentor_id}/"} <= paths)
        operation_ids = [
            schema["paths"][path][method]["operationId"]
            for path in ("/api/v1/manage/mentors/{mentor_id}/", "/api/v1/manage/web-team/{member_id}/")
            for method in ("patch", "put")
        ]
        self.assertEqual(len(operation_ids), len(set(operation_ids)))
