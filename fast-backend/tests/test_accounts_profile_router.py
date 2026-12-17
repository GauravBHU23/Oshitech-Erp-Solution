import unittest
import uuid
from types import SimpleNamespace

from app.accounts.router_profile import router
from app.accounts.schemas import AccountDirectoryEntryOut, ProfileOut, UserOut


class RouteOrderingTests(unittest.TestCase):
    """create-teacher-profile is a literal path segment that would otherwise be
    swallowed by the generic /{action_name}/ POST route — Starlette matches
    routes in registration order, so the specific route must come first."""

    def test_create_teacher_profile_route_is_registered_before_the_generic_action_route(self):
        paths = [route.path for route in router.routes if "POST" in route.methods]
        specific_index = paths.index("/users/{user_id}/create-teacher-profile/")
        generic_index = paths.index("/users/{user_id}/{action_name}/")
        self.assertLess(specific_index, generic_index)


class ProfilePhotoUrlTests(unittest.TestCase):
    """Matches UserSerializer.get_profile_photo: the API must never leak the raw
    storage path, only the access-controlled serving URL."""

    def test_profile_photo_becomes_a_serving_url_when_present(self):
        user = SimpleNamespace(
            id=uuid.uuid4(), email="t@example.invalid", first_name="T", last_name="U",
            role="teacher", school_id=None, phone="", profile_photo="profile-photos/x/y.jpg",
        )
        result = UserOut.model_validate(user)
        self.assertEqual(result.profile_photo, f"/api/v1/auth/profile-photos/{user.id}/")

    def test_profile_photo_is_none_when_blank(self):
        user = SimpleNamespace(
            id=uuid.uuid4(), email="t@example.invalid", first_name="T", last_name="U",
            role="teacher", school_id=None, phone="", profile_photo="",
        )
        result = UserOut.model_validate(user)
        self.assertIsNone(result.profile_photo)


class SchemaShapeTests(unittest.TestCase):
    def test_account_directory_entry_defaults(self):
        import datetime

        entry = AccountDirectoryEntryOut(
            id=uuid.uuid4(), email="a@example.invalid", first_name="A", last_name="B",
            phone="", role="teacher", school=None, is_active=True, date_joined=datetime.datetime.now(datetime.timezone.utc),
        )
        self.assertEqual(entry.teacher_assignments, [])
        self.assertEqual(entry.profile_details, {})
        self.assertEqual(entry.school_name, "")
