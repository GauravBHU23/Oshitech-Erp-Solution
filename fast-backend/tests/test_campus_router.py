import unittest
from datetime import date, time

from app.campus.schemas import (
    HomeworkCreate,
    LeaveRequestCreate,
    LibraryBookCreate,
    NoticeCreate,
    ParentTeacherAppointmentCreate,
    TimetableEntryCreate,
)
from app.core.roles import Role


class NoticeCreateTests(unittest.TestCase):
    def test_rejects_end_date_before_event_date(self):
        with self.assertRaises(Exception):
            NoticeCreate(title="T", event_date=date(2026, 6, 10), end_date=date(2026, 6, 1))

    def test_rejects_expires_before_publish(self):
        with self.assertRaises(Exception):
            NoticeCreate(title="T", publish_on=date(2026, 6, 10), expires_on=date(2026, 6, 1))

    def test_accepts_valid_notice(self):
        notice = NoticeCreate(title="Holiday notice")
        self.assertEqual(notice.title, "Holiday notice")


class LibraryBookCreateTests(unittest.TestCase):
    def test_rejects_available_exceeding_total(self):
        with self.assertRaises(Exception):
            LibraryBookCreate(title="Book", total_copies=2, available_copies=5)

    def test_accepts_equal_available_and_total(self):
        book = LibraryBookCreate(title="Book", total_copies=3, available_copies=3)
        self.assertEqual(book.available_copies, 3)


class TimetableEntryCreateTests(unittest.TestCase):
    def _kwargs(self, **overrides):
        import uuid

        kwargs = dict(classroom=uuid.uuid4(), day=1, period=1, start_time=time(9, 0), end_time=time(10, 0), subject=uuid.uuid4())
        kwargs.update(overrides)
        return kwargs

    def test_rejects_end_before_start(self):
        with self.assertRaises(Exception):
            TimetableEntryCreate(**self._kwargs(start_time=time(10, 0), end_time=time(9, 0)))

    def test_rejects_day_out_of_range(self):
        with self.assertRaises(Exception):
            TimetableEntryCreate(**self._kwargs(day=7))

    def test_accepts_valid_entry(self):
        entry = TimetableEntryCreate(**self._kwargs())
        self.assertEqual(entry.day, 1)


class HomeworkCreateTests(unittest.TestCase):
    def test_rejects_due_date_before_assigned_date(self):
        import uuid

        with self.assertRaises(Exception):
            HomeworkCreate(classroom=uuid.uuid4(), subject=uuid.uuid4(), title="HW", assigned_on=date(2026, 6, 10), due_date=date(2026, 6, 1))


class LeaveRequestCreateTests(unittest.TestCase):
    def test_rejects_to_date_before_from_date(self):
        with self.assertRaises(Exception):
            LeaveRequestCreate(from_date=date(2026, 6, 10), to_date=date(2026, 6, 1), reason="x")

    def test_accepts_same_day_leave(self):
        leave = LeaveRequestCreate(from_date=date(2026, 6, 10), to_date=date(2026, 6, 10), reason="Sick")
        self.assertEqual(leave.from_date, leave.to_date)


class ParentTeacherAppointmentCreateTests(unittest.TestCase):
    def test_rejects_end_before_start(self):
        import uuid
        from datetime import datetime, timezone

        with self.assertRaises(Exception):
            ParentTeacherAppointmentCreate(
                teacher=uuid.uuid4(),
                starts_at=datetime(2026, 6, 10, 11, 0, tzinfo=timezone.utc),
                ends_at=datetime(2026, 6, 10, 10, 0, tzinfo=timezone.utc),
            )


class RoleConstantsTests(unittest.TestCase):
    def test_leave_write_roles_include_all_applicant_roles(self):
        from app.campus.router import LEAVE_WRITE_ROLES

        role_values = {r.value for r in LEAVE_WRITE_ROLES}
        self.assertIn(Role.TEACHER.value, role_values)
        self.assertIn(Role.STUDENT.value, role_values)
        self.assertIn(Role.EXAM_CONTROLLER.value, role_values)
        self.assertIn(Role.SCHOOL_ADMIN.value, role_values)
        self.assertNotIn(Role.SUPER_ADMIN.value, role_values)
