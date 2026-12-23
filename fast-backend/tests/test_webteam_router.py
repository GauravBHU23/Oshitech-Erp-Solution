import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.core.errors import ApiError
from app.core.models import WebTeamMember
from app.core.router_webteam import _apply, _public, router
from tests.test_mentors_router import _png, _Upload


def _blank():
    return WebTeamMember(name="", role="", group="developer", organization="", skills="", photo="", email="",
                         linkedin_url="", github_url="", portfolio_url="", display_order=0)


class WebTeamRouterTests(unittest.IsolatedAsyncioTestCase):
    async def test_create_saves_fields_and_photo(self):
        with tempfile.TemporaryDirectory() as media, patch("app.core.router_mentors.get_settings", return_value=SimpleNamespace(media_root=media)):
            member = _blank()
            await _apply(member, {"name": " Asha Rao ", "role": "Frontend Developer", "group": "designer",
                                  "github_url": "https://github.com/example", "email": "a@example.com", "photo": _Upload(_png())}, creating=True)
            self.assertEqual((member.name, member.group, member.is_published), ("Asha Rao", "designer", True))
            self.assertTrue(member.photo.startswith("web-team/") and member.photo.endswith(".png"))

    async def test_rejects_bad_group_name_email_and_url(self):
        for form in ({"name": "A"}, {"name": "Good Name", "group": "boss"}, {"name": "Good Name", "email": "nope"},
                     {"name": "Good Name", "linkedin_url": "linkedin"}):
            with self.assertRaises(ApiError):
                await _apply(_blank(), form, creating=True)

    async def test_public_output_has_no_admin_fields(self):
        member = _blank()
        member.name = "Kept"
        self.assertNotIn("is_published", _public(member))

    def test_routes_registered(self):
        paths = {route.path for route in router.routes}
        for path in ("/web-team/", "/web-team/{member_id}/photo/", "/manage/web-team/", "/manage/web-team/{member_id}/"):
            self.assertIn(path, paths)
