import unittest

from app.core.router_feedback import _public
from app.core.models import WebsiteFeedback
from app.main import app


class WebsiteFeedbackRouterTests(unittest.TestCase):
    def test_routes_are_mounted(self):
        paths = app.openapi()["paths"]
        self.assertIn("/api/v1/website-feedback/", paths)
        self.assertIn("/api/v1/manage/website-feedback/", paths)
        self.assertIn("/api/v1/manage/website-feedback/{feedback_id}/", paths)

    def test_public_row_hides_moderation_flag(self):
        item = WebsiteFeedback(name="Asha", designation="Parent", rating=5, message="Very helpful site.", is_published=True)
        row = _public(item)
        self.assertEqual(row["rating"], 5)
        self.assertNotIn("is_published", row)

    def test_table_matches_django(self):
        self.assertEqual(WebsiteFeedback.__tablename__, "core_websitefeedback")
