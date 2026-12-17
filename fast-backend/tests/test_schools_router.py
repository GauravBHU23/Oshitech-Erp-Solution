import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from app.core.errors import ApiError
from app.core.roles import Role
from app.schools.router import _check_admin_only, _check_create, _check_read
from app.schools.schemas import CreateSchoolStaffIn, SchoolCreate, SchoolUpdate


def _user(role, school_id=None):
    return SimpleNamespace(user=SimpleNamespace(role=role, school_id=school_id))


def _db_with_existing_school(exists: bool):
    db = AsyncMock()
    db.scalar.return_value = uuid.uuid4() if exists else None
    return db


class SchoolCreateSchemaTests(unittest.TestCase):
    def test_rejects_invalid_pincode(self):
        with self.assertRaises(Exception):
            SchoolCreate(name="Test School", code="TS1", pincode="12AB56")

    def test_accepts_valid_six_digit_pincode(self):
        school = SchoolCreate(name="Test School", code="TS1", pincode="110001")
        self.assertEqual(school.pincode, "110001")

    def test_blank_pincode_allowed(self):
        school = SchoolCreate(name="Test School", code="TS1", pincode="")
        self.assertEqual(school.pincode, "")

    def test_normalizes_landline_style_phone(self):
        school = SchoolCreate(name="Test School", code="TS1", phone="011-23456789")
        self.assertEqual(school.phone, "01123456789")

    def test_rejects_too_short_phone(self):
        with self.assertRaises(Exception):
            SchoolCreate(name="Test School", code="TS1", phone="123")


class SchoolUpdateSchemaTests(unittest.TestCase):
    def test_unset_fields_are_not_included(self):
        update = SchoolUpdate(name="New Name")
        dumped = update.model_dump(exclude_unset=True)
        self.assertEqual(dumped, {"name": "New Name"})

    def test_rejects_invalid_pincode_when_provided(self):
        with self.assertRaises(Exception):
            SchoolUpdate(pincode="abc")


class CreateSchoolStaffSchemaTests(unittest.TestCase):
    def test_lowercases_email(self):
        staff = CreateSchoolStaffIn(email="Admin@EXAMPLE.com", first_name="A", password="x")
        self.assertEqual(staff.email, "admin@example.com")

    def test_rejects_invalid_mobile(self):
        with self.assertRaises(Exception):
            CreateSchoolStaffIn(email="a@example.com", first_name="A", password="x", phone="123")


class ReadPermissionTests(unittest.IsolatedAsyncioTestCase):
    async def test_super_admin_always_passes(self):
        db = AsyncMock()
        await _check_read(_user(Role.SUPER_ADMIN.value), db)  # must not raise
        db.scalar.assert_not_called()

    async def test_school_admin_with_school_passes(self):
        db = _db_with_existing_school(exists=True)
        await _check_read(_user(Role.SCHOOL_ADMIN.value, school_id=uuid.uuid4()), db)

    async def test_unassigned_school_admin_passes_when_no_school_exists_yet(self):
        db = _db_with_existing_school(exists=False)
        await _check_read(_user(Role.SCHOOL_ADMIN.value, school_id=None), db)  # must not raise

    async def test_unassigned_school_admin_rejected_once_a_school_exists(self):
        db = _db_with_existing_school(exists=True)
        with self.assertRaises(ApiError) as raised:
            await _check_read(_user(Role.SCHOOL_ADMIN.value, school_id=None), db)
        self.assertEqual(raised.exception.status_code, 403)

    async def test_role_without_school_access_is_rejected(self):
        # ACCOUNTANT is not in ALL_SCHOOL_ROLES/READ_ROLES (Django's SchoolViewSet
        # only grants read_roles = ALL_SCHOOL_ROLES, which excludes Accountant).
        db = _db_with_existing_school(exists=True)
        with self.assertRaises(ApiError):
            await _check_read(_user(Role.ACCOUNTANT.value, school_id=uuid.uuid4()), db)


class CreatePermissionTests(unittest.IsolatedAsyncioTestCase):
    async def test_super_admin_always_passes(self):
        db = AsyncMock()
        await _check_create(_user(Role.SUPER_ADMIN.value), db)

    async def test_bootstrap_eligible_admin_passes_when_no_school_exists(self):
        db = _db_with_existing_school(exists=False)
        await _check_create(_user(Role.SCHOOL_ADMIN.value, school_id=None), db)

    async def test_ordinary_school_admin_cannot_create_another_school(self):
        db = _db_with_existing_school(exists=True)
        with self.assertRaises(ApiError) as raised:
            await _check_create(_user(Role.SCHOOL_ADMIN.value, school_id=uuid.uuid4()), db)
        self.assertEqual(raised.exception.status_code, 403)

    async def test_teacher_cannot_create_a_school(self):
        db = _db_with_existing_school(exists=False)
        with self.assertRaises(ApiError):
            await _check_create(_user(Role.TEACHER.value, school_id=None), db)


class AdminOnlyPermissionTests(unittest.TestCase):
    def test_super_admin_passes(self):
        _check_admin_only(_user(Role.SUPER_ADMIN.value))  # must not raise

    def test_school_admin_rejected(self):
        with self.assertRaises(ApiError) as raised:
            _check_admin_only(_user(Role.SCHOOL_ADMIN.value, school_id=uuid.uuid4()))
        self.assertEqual(raised.exception.status_code, 403)
