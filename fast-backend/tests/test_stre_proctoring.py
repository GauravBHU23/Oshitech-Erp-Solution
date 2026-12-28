"""STRE exam checks with isolated DB results and real JPEG decoding/storage."""
import io
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi import Response, UploadFile
from PIL import Image
from starlette.datastructures import Headers

from app.core.errors import ApiError
from app.stre import admin_router, exam_engine, exam_router, files
from app.stre.models import StreExamSession, StreRegistration, StreProctorSnapshot
from app.stre.schemas import StreExamTokenIn


def jpeg(data=None):
    buffer = io.BytesIO()
    if data is None:
        Image.new("RGB", (16, 16), "green").save(buffer, "JPEG")
    else:
        buffer.write(data)
    buffer.seek(0)
    return UploadFile(buffer, filename="image.jpg", headers=Headers({"content-type": "image/jpeg"}))


def result(value):
    row = Mock()
    row.scalar_one_or_none.return_value = value
    row.scalar_one.return_value = value
    row.scalars.return_value.all.return_value = value
    return row


class ProctorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = Mock(execute=AsyncMock(), commit=AsyncMock(), flush=AsyncMock())
        self.now = datetime.now(exam_engine.IST)
        self.exam = SimpleNamespace(id=uuid.uuid4(), exam_date=self.now.date(),
            online_window_start=time.min, online_window_end=time.max, online_exam_open=True, negative_marking=0)
        self.reg = StreRegistration(id=uuid.uuid4(), exam_id=self.exam.id, exam_mode="online", status="paid")
        self.session = StreExamSession(id=uuid.uuid4(), registration_id=self.reg.id, status="not_started")
        self.admin = SimpleNamespace(user=SimpleNamespace(role="stre_admin"))

    async def test_check_creates_session_without_starting(self):
        self.db.execute.side_effect = [result(self.reg), result(self.exam), result(self.reg.id), result(None)]
        # The SQLAlchemy defaults are normally populated on flush.
        async def flush():
            self.db.add.call_args.args[0].status = "not_started"
        self.db.flush.side_effect = flush
        state = await exam_router.system_check(StreExamTokenIn(token="qa"), self.db)
        session = self.db.add.call_args.args[0]
        self.assertIsNotNone(session.system_check_passed_at)
        self.assertEqual((state["status"], state["questions"], state["started_at"]), ("not_started", [], None))
        self.db.commit.assert_awaited_once()

    async def test_start_requires_fresh_check_and_submit_requires_start(self):
        for seconds in (None, 601):
            self.session.system_check_passed_at = self.now - timedelta(seconds=seconds) if seconds else None
            self.db.execute.return_value = result(self.session)
            with self.assertRaises(ApiError) as ctx:
                await exam_engine.start_session(self.db, self.reg, self.exam)
            self.assertIn("system check", ctx.exception.errors["detail"])
        with self.assertRaises(ApiError):
            await exam_engine.grade_and_submit(self.db, self.session, self.reg)
        self.session.system_check_passed_at = self.now
        self.exam.online_duration_minutes = 60
        self.db.execute.side_effect = [result(self.session), result([SimpleNamespace(id=uuid.uuid4())]), result(None), result([])]
        started = await exam_engine.start_session(self.db, self.reg, self.exam)
        self.assertEqual(started.status, "in_progress")

    async def test_start_filters_questions_to_registration_class_band(self):
        self.reg.class_level = "8"
        self.reg.subject = "Math"
        self.exam.online_duration_minutes = 60
        self.session.system_check_passed_at = self.now
        question = SimpleNamespace(id=uuid.uuid4(), subject="", section="Math", order=1, created_at=self.now)
        self.db.execute.side_effect = [result(self.session), result([question]), result(None), result([])]

        await exam_engine.start_session(self.db, self.reg, self.exam)

        question_query = self.db.execute.call_args_list[1].args[0]
        self.assertIn("6-8", question_query.compile().params.values())
        self.assertEqual(self.session.question_order, [str(question.id)])

    async def test_section_plan_is_server_timed_and_advance_moves_next_deadline(self):
        self.exam.online_duration_minutes = 60
        self.exam.section_time_limits = {"Section A": 30, "Section B": 30}
        self.session.system_check_passed_at = self.now
        first = SimpleNamespace(id=uuid.uuid4(), subject="", section="Section A", order=1, created_at=self.now)
        second = SimpleNamespace(id=uuid.uuid4(), subject="", section="Section B", order=2, created_at=self.now)
        self.db.execute.side_effect = [result(self.session), result([first, second]), result(None), result([])]

        started = await exam_engine.start_session(self.db, self.reg, self.exam)

        self.assertEqual([part["label"] for part in started.section_plan], ["Section A", "Section B"])
        self.assertEqual(started.section_plan[0]["question_ids"], [str(first.id)])
        self.assertEqual(started.section_plan[1]["question_ids"], [str(second.id)])
        old_total = datetime.fromisoformat(started.section_plan[-1]["ends_at"]) - datetime.fromisoformat(started.section_plan[0]["starts_at"])
        self.assertEqual(old_total, timedelta(minutes=60))
        self.db.execute.side_effect = None
        self.db.execute.return_value = result(started)
        with self.assertRaises(ApiError):
            await exam_engine.save_answer(self.db, started, second.id, None)

        moved = await exam_engine.advance_section(self.db, started)
        self.assertEqual(exam_engine._active_section(moved)[1]["label"], "Section B")
        self.assertLessEqual(abs((datetime.fromisoformat(moved.section_plan[1]["starts_at"]) - datetime.now(exam_engine.IST)).total_seconds()), 2)

    async def test_wrong_token_or_inactive_session(self):
        for reg in (None, self.reg):
            self.db.execute.side_effect = [result(reg), result(None)]
            with self.assertRaises(ApiError) as ctx:
                await exam_router.upload_snapshot("invalid", jpeg(), self.db)
            self.assertEqual(ctx.exception.status_code, 404)
        query = str(self.db.execute.call_args.args[0])
        self.assertIn("ends_at >", query)
        self.assertIn("status =", query)
        self.db.add.assert_not_called()

    async def test_snapshots_are_private_and_scoped(self):
        self.session.status = "in_progress"
        self.db.execute.side_effect = [result(self.reg), result(self.session), result(None)]
        with tempfile.TemporaryDirectory() as directory:
            config = SimpleNamespace(media_root=directory)
            with patch.object(files, "get_settings", return_value=config), patch("app.stre.public_router.get_settings", return_value=config):
                self.assertEqual(await exam_router.upload_snapshot("qa", jpeg(), self.db), {"detail":"ok"})
                row = self.db.add.call_args.args[0]
                self.assertIsInstance(row, StreProctorSnapshot)
                self.assertEqual(row.session_id, self.session.id)
                self.assertTrue((Path(directory) / row.image).is_file())
                row.id, row.captured_at = uuid.uuid4(), self.now
                self.db.execute.side_effect = [result(self.reg), result([row]), result(row), result(None)]
                listing = await admin_router.registration_snapshots(self.reg.id, Response(), self.admin, self.db)
                self.assertIn(str(row.id), listing[0].url)
                response = await admin_router.registration_snapshot_file(self.reg.id, row.id, self.admin, self.db)
                self.assertEqual(response.media_type, "image/jpeg")
                self.assertIn("no-store", response.headers["cache-control"])
                with self.assertRaises(ApiError):
                    await admin_router.registration_snapshot_file(uuid.uuid4(), row.id, self.admin, self.db)
                self.assertIn("registration_id =", str(self.db.execute.call_args.args[0]))
                denied = SimpleNamespace(user=SimpleNamespace(role="student"))
                with self.assertRaises(ApiError) as ctx:
                    await admin_router.registration_snapshots(self.reg.id, Response(), denied, self.db)
                self.assertEqual(ctx.exception.status_code, 403)
                with self.assertRaises(ApiError):
                    await admin_router.registration_snapshot_file(self.reg.id, row.id, denied, self.db)

    async def test_corrupt_and_oversized_files(self):
        for content in (b"not jpeg", b"\xff\xd8\xffbad", bytes(1024 * 1024 + 1)):
            with self.assertRaises(ApiError):
                await files.validate_snapshot(jpeg(content))


class ExamMonitoringRouteTests(unittest.TestCase):
    def test_candidate_and_admin_monitor_routes_are_registered(self):
        candidate_paths = {route.path for route in exam_router.router.routes}
        admin_paths = {route.path for route in admin_router.router.routes}
        self.assertIn("/exam/ping/", candidate_paths)
        self.assertIn("/exam/report-issue/", candidate_paths)
        self.assertIn("/admin/online-monitor/", admin_paths)
        self.assertIn("/admin/online-monitor/{reg_id}/resolve/", admin_paths)


class WarningTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = Mock(execute=AsyncMock(), commit=AsyncMock(), flush=AsyncMock())
        now = datetime.now(exam_engine.IST)
        self.reg = StreRegistration(id=uuid.uuid4(), exam_mode="online", status="paid")
        self.session = StreExamSession(id=uuid.uuid4(), registration_id=self.reg.id, status="in_progress",
                                       ends_at=now + timedelta(minutes=30), warnings=[], warning_count=0, auto_submit_reason="")

    async def test_unknown_kind_and_not_started_are_rejected(self):
        with self.assertRaises(ApiError):
            await exam_engine.record_warning(self.db, self.reg, "dance")
        self.session.status = "not_started"
        self.db.execute.side_effect = [result(self.reg.id), result(self.session)]
        with self.assertRaises(ApiError):
            await exam_engine.record_warning(self.db, self.reg, "no_face")

    async def test_duplicate_signal_counts_once(self):
        self.db.execute.side_effect = [result(self.reg.id), result(self.session)] * 2
        _, first = await exam_engine.record_warning(self.db, self.reg, "tab_switch")
        _, second = await exam_engine.record_warning(self.db, self.reg, "fullscreen_exit")
        self.assertEqual((first, second, self.session.warning_count), (True, False, 1))

    async def test_sixth_warning_auto_submits(self):
        old = (datetime.now(exam_engine.IST) - timedelta(minutes=1)).isoformat()
        self.session.warnings = [{"kind": "tab_switch", "at": old}] * 5
        self.session.warning_count = 5
        self.db.execute.side_effect = [result(self.reg.id), result(self.session)]
        with patch.object(exam_engine, "grade_and_submit", AsyncMock(return_value=self.session)) as submit:
            _, counted = await exam_engine.record_warning(self.db, self.reg, "no_face")
        self.assertTrue(counted)
        self.assertEqual(self.session.warning_count, 6)
        self.assertIn("suspicious", self.session.auto_submit_reason)
        submit.assert_awaited_once_with(self.db, self.session, self.reg, auto=True)

    async def test_fifth_warning_does_not_submit(self):
        old = (datetime.now(exam_engine.IST) - timedelta(minutes=1)).isoformat()
        self.session.warnings = [{"kind": "tab_switch", "at": old}] * 4
        self.db.execute.side_effect = [result(self.reg.id), result(self.session)]
        with patch.object(exam_engine, "grade_and_submit", AsyncMock()) as submit:
            await exam_engine.record_warning(self.db, self.reg, "no_face")
        self.assertEqual(self.session.warning_count, 5)
        submit.assert_not_awaited()
