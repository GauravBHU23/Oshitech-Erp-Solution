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
            online_window_start=time.min, online_window_end=time.max, negative_marking=0)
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
        self.db.execute.side_effect = [result(self.session), result([SimpleNamespace(id=uuid.uuid4())]), result([])]
        started = await exam_engine.start_session(self.db, self.reg, self.exam)
        self.assertEqual(started.status, "in_progress")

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
