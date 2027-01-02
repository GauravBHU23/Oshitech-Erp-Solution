import io
import base64
import datetime
import hashlib
import hmac
import re
import tempfile
from decimal import Decimal
from unittest import mock

from cryptography.fernet import Fernet
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from apps.core.roles import Role
from apps.core.tests import PW, User, make_school

from . import emails, exam_engine, security
from .models import StreCaptcha, StreEmailLog, StreExam, StreExamSession, StreExamSlot, StreFeedback, StreQuestion, StreQuestionOption, StreRegistration, StreSubject
from .security import TURNSTILE_TEST_TOKEN, make_email_token

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
MEDIA = tempfile.mkdtemp()


def image(name="photo.png"):
    return SimpleUploadedFile(name, PNG, content_type="image/png")


@override_settings(MEDIA_ROOT=MEDIA, RAZORPAY_KEY_ID="", RAZORPAY_KEY_SECRET="", PHONEPE_CLIENT_ID="", PHONEPE_CLIENT_SECRET="", PHONEPE_WEBHOOK_USERNAME="", PHONEPE_WEBHOOK_PASSWORD="", CASHFREE_APP_ID="", CASHFREE_SECRET_KEY="", CASHFREE_ENV="", CASHFREE_NOTIFY_URL="", STRE_PAYMENT_FORM_URL="", STRE_PAYMENT_MODE="", STRE_EMAIL_SYNC=True, STRE_UPI_ID="stre@upi", AADHAAR_ENCRYPTION_KEY=Fernet.generate_key().decode())
class StreBase(APITestCase):
    def setUp(self):
        cache.clear()
        today = timezone.localdate()
        self.exam = StreExam.objects.create(code="STRE26", exam_date=today + datetime.timedelta(days=30), last_date=today + datetime.timedelta(days=10), fee=200, venue="Main Hall", auto_admit_card=False)
        StreSubject.objects.create(name="Mathematics")
        self.stre_admin = User.objects.create_user(email="exam@stre.com", password=PW, role=Role.STRE_ADMIN)
        self.roll1 = f"{self.exam.exam_date:%y}000001"  # roll no: sirf number, registration no se alag

    def form(self, **overrides):
        data = {
            "first_name": "Riya", "last_name": "Verma", "email": "riya@example.com", "mobile": "9876543210",
            "date_of_birth": "2010-08-15",
            "father_name": "Mohan Verma", "gender": "female", "caste_category": "obc", "state_code": "9",
            "class_level": "8", "school_name": "Kendriya Vidyalaya BHU", "address": "12 Lanka Road, Varanasi 221005",
            "subject": "Mathematics", "subject_interest": "Algebra",
            "interests": ["Game Development", "Chess"], "aim_of_life": "To become a scientist",
            "aadhaar_number": "123456789012", "photo": image(), "signature": image("sign.png"),
            **self.captcha(),
        }
        data.update(overrides)
        if "email_token" not in overrides:  # email OTP se verified hone ka saboot
            data["email_token"] = make_email_token(data["email"])
        return data

    def captcha(self):
        """Text captcha jiska jawab pata hai + Turnstile test token — dono layers."""
        c = StreCaptcha.objects.create(answer_hash=security._hash("AC2EK"), expires_at=timezone.now() + datetime.timedelta(minutes=5))
        return {"captcha_id": str(c.pk), "captcha": "AC2EK", "turnstile_token": TURNSTILE_TEST_TOKEN}

    def admit(self, token):
        c = self.captcha()
        return self.client.post("/api/v1/stre/admit-card/", {"token": token, **c})

    def register(self, **overrides):
        return self.client.post("/api/v1/stre/register/", self.form(**overrides), format="multipart")


class StrePublicTests(StreBase):
    def test_registration_without_signature(self):
        data = self.form()
        data.pop("signature")
        response = self.client.post("/api/v1/stre/register/", data, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(StreRegistration.objects.get().signature)

    @override_settings(STRE_EMAIL_SYNC=False)
    def test_registration_queues_confirmation_after_commit(self):
        with mock.patch("apps.stre.tasks.process_stre_email_logs.delay") as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.register()
                self.assertEqual(response.status_code, 201, response.data)
                enqueue.assert_not_called()
            entry = StreEmailLog.objects.get(kind="registration")
            enqueue.assert_called_once_with([str(entry.pk)])
            self.assertEqual(entry.status, "queued")
            self.assertFalse(mail.outbox)

    def test_public_info_and_registration_sends_email(self):
        info = self.client.get("/api/v1/stre/public/").data
        self.assertEqual(info["exam"]["code"], "STRE26")
        self.assertIn("Mathematics", info["subjects"])
        self.assertFalse(info["payment"]["online"])
        res = self.register()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["registration_no"], "STRE26-000001")
        self.assertEqual(res.data["status"], "payment_pending")
        reg = StreRegistration.objects.get()
        self.assertEqual(reg.gender, "female")
        self.assertEqual(reg.caste_category, "obc")
        self.assertEqual(reg.state_code, "9")
        self.assertEqual(reg.interests, ["Game Development", "Chess"])
        self.assertEqual(reg.aadhaar_last4, "9012")
        self.assertNotIn("123456789012", reg.aadhaar_encrypted)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("STRE26-000001", mail.outbox[0].subject)

    def test_registration_capitalizes_text_field_initials(self):
        response = self.register(
            first_name="riya",
            last_name="verma",
            father_name="mohan kumar",
            school_name="kendriya vidyalaya bhu",
            address="12 lanka road, varanasi 221005",
            subject="mathematics",
            subject_interest="algebra and physics",
            interests=["game development", "chess"],
            aim_of_life="to become a scientist",
        )
        self.assertEqual(response.status_code, 201, response.data)
        registration = StreRegistration.objects.get()
        self.assertEqual(registration.first_name, "Riya")
        self.assertEqual(registration.last_name, "Verma")
        self.assertEqual(registration.father_name, "Mohan Kumar")
        self.assertEqual(registration.school_name, "Kendriya Vidyalaya Bhu")
        self.assertEqual(registration.address, "12 Lanka Road, Varanasi 221005")
        self.assertEqual(registration.subject, "Mathematics")
        self.assertEqual(registration.subject_interest, "Algebra And Physics")
        self.assertEqual(registration.interests, ["Game Development", "Chess"])
        self.assertEqual(registration.aim_of_life, "To Become A Scientist")

    def test_public_info_uses_a_separate_limit(self):
        cache.set("throttle_anon_127.0.0.1", 60, timeout=60)
        cache.set("throttle_stre_127.0.0.1", 150, timeout=3600)
        response = self.client.get("/api/v1/stre/public/")
        self.assertEqual(response.status_code, 200, response.data)
        cache.set("throttle_stre_public_info_127.0.0.1", 120, timeout=60)
        self.assertEqual(self.client.get("/api/v1/stre/public/").status_code, 429)
        self.assertEqual(self.client.get("/api/v1/auth/csrf/").status_code, 200)

    def test_public_info_payload_is_cached(self):
        from apps.stre.views import PublicInfoView

        with mock.patch(
            "apps.stre.views.PublicInfoView._cached_payload",
            wraps=PublicInfoView._cached_payload,
        ) as payload:
            self.client.get("/api/v1/stre/public/")
            self.client.get("/api/v1/stre/public/")
        payload.assert_called_once()

    def test_custom_subject_and_validation_errors(self):
        self.assertEqual(self.register(subject="Astronomy").status_code, 201)
        bad = self.register(email="x@example.com", mobile="12345", first_name="R2", aadhaar_number="123", interests=[], signature=SimpleUploadedFile("s.txt", b"hello"))
        self.assertEqual(bad.status_code, 400)
        for field in ("mobile", "first_name", "aadhaar_number", "interests", "signature"):
            self.assertIn(field, bad.data)

    def test_registration_rejects_invalid_demographic_choices(self):
        for field, value in (("gender", "invalid"), ("caste_category", "invalid"), ("state_code", "99")):
            with self.subTest(field=field):
                response = self.register(**{field: value})
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)

    def test_duplicate_email_or_mobile_blocked(self):
        self.register()
        self.assertIn("email", self.register(mobile="9123456789").data)
        self.assertIn("mobile", self.register(email="other@example.com").data)

    def test_closed_registration(self):
        self.exam.registration_open = False
        self.exam.save()
        self.assertEqual(self.register().status_code, 400)

    def test_free_exam_is_paid_immediately(self):
        self.exam.fee = 0
        self.exam.save()
        self.assertEqual(self.register().data["status"], "paid")  # free exam: paid registration, admit card manual

    def test_status_lookup_returns_candidate_identity_after_matching_registration_and_dob(self):
        registration = self.register().data
        reg_no = registration["registration_no"]
        status = self.client.post("/api/v1/stre/status/", {"registration_no": reg_no, "date_of_birth": "2010-08-15", **self.captcha()})
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.data, {
            "status": "payment_pending",
            "status_label": "Payment pending",
            "access_token": registration["access_token"],
            "registration_no": reg_no,
            "roll_no": "",
            "full_name": "Riya Verma",
            "date_of_birth": "2010-08-15",
            "amount": Decimal("200.00"),
            "payment_method": "",
            "payment_reference": "",
            "paid_at": None,
            "payment_attempts": 0,
            "last_payment_status": "",
            "last_payment_error": "",
            "results_published": False,
            "exam_mode": "offline",
        })
        token_status = self.client.post("/api/v1/stre/status/", {"token": registration["access_token"]})
        self.assertEqual(token_status.data, status.data)
        self.assertEqual(self.client.post("/api/v1/stre/status/", {"registration_no": reg_no, "date_of_birth": "2010-08-16", **self.captcha()}).status_code, 400)
        self.assertEqual(self.client.post("/api/v1/stre/status/", {"registration_no": reg_no, "mobile": "9876543210", **self.captcha()}).status_code, 400)  # mobile no longer works


class StreFlowTests(StreBase):
    def test_upi_payment_verified_then_admit_card_emailed(self):
        data = self.register().data
        token = data["access_token"]
        self.assertEqual(self.client.post("/api/v1/stre/pay/manual/", {"token": token, "reference": "ab"}).status_code, 400)
        res = self.client.post("/api/v1/stre/pay/manual/", {"token": token, "reference": "UTR123456789"})
        self.assertEqual(res.data["status"], "payment_submitted")
        self.assertEqual(self.admit(token).status_code, 400)

        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.get("/api/v1/stre/admin/registrations/?status=payment_submitted").data["count"], 1)
        verified = self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {}).data
        self.assertEqual(verified["status"], "paid")
        self.assertFalse(any("admit card" in m.subject.lower() for m in mail.outbox))
        gen = self.client.post("/api/v1/stre/admin/registrations/generate-admit-cards/", {"exam": str(self.exam.id)})
        self.assertEqual(gen.data["issued"], 1)  # admit card sirf admin ke generate-admit-cards se banta hai, payment par nahi
        self.assertEqual(self.client.get(f"/api/v1/stre/admin/registrations/{reg.id}/file/photo/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/stre/admin/registrations/{reg.id}/").data["aadhaar_number"], "XXXX XXXX 9012")
        csv = self.client.get("/api/v1/stre/admin/registrations/export/")
        self.assertIn("STRE26-000001", csv.content.decode("utf-8"))

        self.client.force_authenticate(None)
        card = self.admit(token)
        self.assertEqual(card.status_code, 200)
        self.assertEqual(card.data["roll_no"], self.roll1)
        self.assertEqual(self.client.get(f"/api/v1/stre/files/{token}/photo/").status_code, 200)
        self.assertTrue(self.client.get(f"/api/v1/stre/verify/{self.roll1}/").data["valid"])

    def test_registration_pdf_downloads_after_payment_not_before(self):
        registration = self.register().data
        token = registration["access_token"]

        # Payment pending: only the fee-pending registration slip
        before = self.client.post("/api/v1/stre/registration/download/", {"token": token})
        self.assertEqual(before.status_code, 200)
        self.assertIn("Registration-Slip", before["Content-Disposition"])

        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {})
        self.client.force_authenticate(None)

        after = self.client.post("/api/v1/stre/registration/download/", {"token": token})
        self.assertEqual(after.status_code, 200)
        self.assertEqual(after["Content-Type"], "application/pdf")
        self.assertIn("attachment;", after["Content-Disposition"])
        self.assertTrue(after.content.startswith(b"%PDF-"))

    def test_question_paper_pdf_only_for_paid_offline_candidates(self):
        q = StreQuestion.objects.create(exam=self.exam, text="2 + 2 = ?", order=1)
        StreQuestionOption.objects.create(question=q, text="3", order=1)
        StreQuestionOption.objects.create(question=q, text="4", is_correct=True, order=2)

        registration = self.register(exam_mode="offline").data
        token = registration["access_token"]

        # Not paid yet: no PDF
        before = self.client.post("/api/v1/stre/question-paper/download/", {"token": token})
        self.assertEqual(before.status_code, 400)

        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {})
        self.client.force_authenticate(None)

        after = self.client.post("/api/v1/stre/question-paper/download/", {"token": token})
        self.assertEqual(after.status_code, 200)
        self.assertEqual(after["Content-Type"], "application/pdf")
        self.assertIn("attachment;", after["Content-Disposition"])
        self.assertTrue(after.content.startswith(b"%PDF-"))
        # The correct-answer flag must never leak into the PDF bytes.
        self.assertNotIn(b"is_correct", after.content)

    def test_question_paper_pdf_rejected_for_online_candidates(self):
        q = StreQuestion.objects.create(exam=self.exam, text="2 + 2 = ?", order=1)
        StreQuestionOption.objects.create(question=q, text="4", is_correct=True, order=1)
        StreQuestionOption.objects.create(question=q, text="5", order=2)

        registration = self.register(exam_mode="online").data
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {})
        self.client.force_authenticate(None)

        response = self.client.post("/api/v1/stre/question-paper/download/", {"token": registration["access_token"]})
        self.assertEqual(response.status_code, 400)

    def test_cannot_issue_admit_card_unpaid(self):
        self.register()
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/issue-admit-card/").status_code, 400)

    def test_issued_admit_card_downloads_pdf_directly_without_captcha(self):
        registration = self.register().data
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {})
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/issue-admit-card/", {"send": "false"})
        self.client.force_authenticate(None)

        response = self.client.post("/api/v1/stre/admit-card/download/", {"token": registration["access_token"]})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"%PDF-"))
        self.assertEqual(response["Cache-Control"], "no-store, private")  # NoStoreApiMiddleware sets this for every /api/v1/ response

    @override_settings(RAZORPAY_KEY_ID="rzp_test_x", RAZORPAY_KEY_SECRET="secret123")
    def test_razorpay_signature_verification(self):
        token = self.register().data["access_token"]
        with mock.patch("apps.stre.payments.create_order", return_value="order_ABC"):
            order = self.client.post("/api/v1/stre/pay/order/", {"token": token}).data
        self.assertEqual(order["order_id"], "order_ABC")
        self.assertEqual(order["amount"], 20000)
        bad = self.client.post("/api/v1/stre/pay/verify/", {"token": token, "razorpay_order_id": "order_ABC", "razorpay_payment_id": "pay_1", "razorpay_signature": "wrong"})
        self.assertEqual(bad.status_code, 400)
        sig = hmac.new(b"secret123", b"order_ABC|pay_1", hashlib.sha256).hexdigest()
        ok = self.client.post("/api/v1/stre/pay/verify/", {"token": token, "razorpay_order_id": "order_ABC", "razorpay_payment_id": "pay_1", "razorpay_signature": sig})
        self.assertEqual(ok.data["status"], "paid")


class StreExamSlotTests(StreBase):
    def test_slot_required_when_exam_has_active_slots(self):
        slot = StreExamSlot.objects.create(exam=self.exam, label="Slot 1", slot_time="10:00 AM – 12:00 PM")
        StreExamSlot.objects.create(exam=self.exam, label="Slot 2", slot_time="2:00 PM – 4:00 PM")

        without_slot = self.register()
        self.assertEqual(without_slot.status_code, 400)
        self.assertIn("slot", without_slot.data)

        with_slot = self.register(slot=str(slot.pk))
        self.assertEqual(with_slot.status_code, 201)
        self.assertEqual(with_slot.data["slot_label"], "Slot 1")
        self.assertEqual(with_slot.data["slot_time"], "10:00 AM – 12:00 PM")

    def test_slot_from_another_exam_rejected(self):
        other_exam = StreExam.objects.create(code="STRE27", exam_date=self.exam.exam_date + datetime.timedelta(days=1), last_date=self.exam.last_date, fee=0)
        other_slot = StreExamSlot.objects.create(exam=other_exam, label="Slot 1")
        StreExamSlot.objects.create(exam=self.exam, label="Slot 1")

        res = self.register(slot=str(other_slot.pk))
        self.assertEqual(res.status_code, 400)
        self.assertIn("slot", res.data)

    def test_inactive_slot_not_selectable(self):
        slot = StreExamSlot.objects.create(exam=self.exam, label="Slot 1", is_active=False)
        res = self.register(slot=str(slot.pk))
        self.assertEqual(res.status_code, 400)
        self.assertIn("slot", res.data)

    def test_no_slot_needed_when_exam_has_none(self):
        res = self.register()
        self.assertEqual(res.status_code, 201)

    def test_admit_card_uses_slot_time_over_exam_time(self):
        slot = StreExamSlot.objects.create(exam=self.exam, label="Slot 1", slot_time="9:00 AM – 11:00 AM", venue="Room 4")
        registration = self.register(slot=str(slot.pk)).data
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {})
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/issue-admit-card/", {"send": "false"})
        self.client.force_authenticate(None)

        card = self.admit(registration["access_token"])
        self.assertEqual(card.status_code, 200)
        self.assertEqual(card.data["exam"]["exam_time"], "9:00 AM – 11:00 AM")
        self.assertEqual(card.data["exam"]["venue"], "Room 4")
        self.assertEqual(card.data["slot_label"], "Slot 1")


class StreAccessTests(StreBase):
    def test_school_staff_cannot_access_stre_admin(self):
        school = make_school("a")
        teacher_user = User.objects.create_user(email="t@a.com", password=PW, role=Role.TEACHER, school=school["school"])
        for user in (school["admin"], teacher_user):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get("/api/v1/stre/admin/registrations/").status_code, 403)
            self.assertEqual(self.client.get("/api/v1/stre/admin/dashboard/").status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/v1/stre/admin/registrations/").status_code, 401)

    def test_stre_admin_manages_exam_and_subjects_but_not_school_data(self):
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.post("/api/v1/stre/admin/subjects/", {"name": "Physics"}).status_code, 201)
        self.assertEqual(self.client.post("/api/v1/stre/admin/subjects/", {"name": "physics"}).status_code, 400)
        bad = self.client.post("/api/v1/stre/admin/exams/", {"code": "X1", "exam_date": "2026-01-01", "last_date": "2026-02-01"})
        self.assertIn("last_date", bad.data)
        self.assertEqual(self.client.get("/api/v1/stre/admin/dashboard/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/students/").status_code, 403)
        self.assertEqual(self.client.get("/api/v1/auth/users/").status_code, 403)

    def test_stre_admin_can_log_in_without_school(self):
        self.client.get("/api/v1/auth/csrf/")
        self.client.credentials(HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value)
        from apps.accounts.testutils import login_payload
        res = self.client.post("/api/v1/auth/login/", login_payload("exam@stre.com", PW), format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["user"]["role"], "stre_admin")


class StreExamDateTests(StreBase):
    def test_admin_can_save_valid_section_time_limits(self):
        self.client.force_authenticate(self.stre_admin)
        self.exam.online_duration_minutes = 60
        self.exam.save(update_fields=["online_duration_minutes"])
        response = self.client.patch(
            f"/api/v1/stre/admin/exams/{self.exam.id}/",
            {"section_time_limits": {"Section A": 30, "Section B": 30}}, format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["section_time_limits"], {"Section A": 30, "Section B": 30})

    def test_admin_sets_negative_marking_but_not_below_zero(self):
        self.client.force_authenticate(self.stre_admin)
        url = f"/api/v1/stre/admin/exams/{self.exam.id}/"
        self.assertEqual(self.client.patch(url, {"negative_marking": -1}, format="json").status_code, 400)
        response = self.client.patch(url, {"negative_marking": 0.5}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.exam.refresh_from_db()
        self.assertEqual(self.exam.negative_marking, Decimal("0.50"))

    def test_section_timer_limits_cannot_exceed_exam_duration(self):
        self.client.force_authenticate(self.stre_admin)
        self.exam.online_duration_minutes = 60
        self.exam.save(update_fields=["online_duration_minutes"])
        response = self.client.patch(
            f"/api/v1/stre/admin/exams/{self.exam.id}/",
            {"section_time_limits": {"Section A": 30, "Section B": 31}}, format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("section_time_limits", response.data)

    def test_past_last_date_rejected_and_dashboard_explains(self):
        self.client.force_authenticate(self.stre_admin)
        today = timezone.localdate()
        past = self.client.post("/api/v1/stre/admin/exams/", {"code": "OLD1", "exam_date": (today - datetime.timedelta(days=1)).isoformat(), "last_date": (today - datetime.timedelta(days=2)).isoformat(), "fee": "10", "registration_open": True}, format="json")
        self.assertEqual(past.status_code, 400)
        self.assertIn("last_date", past.data)
        self.assertIn("exam_date", past.data)
        ok = self.client.post("/api/v1/stre/admin/exams/", {"code": "NEW1", "exam_date": (today + datetime.timedelta(days=20)).isoformat(), "last_date": today.isoformat(), "fee": "10", "registration_open": True}, format="json")
        self.assertEqual(ok.status_code, 201, ok.data)

    def test_closed_exam_reason_on_dashboard(self):
        StreExam.objects.filter(pk=self.exam.pk).update(last_date=timezone.localdate() - datetime.timedelta(days=1))
        self.client.force_authenticate(self.stre_admin)
        d = self.client.get("/api/v1/stre/admin/dashboard/").data
        self.assertIsNone(d["open_exam"])
        self.assertIn("has passed", d["closed_exams"][0]["reason"])
        res = self.client.patch(f"/api/v1/stre/admin/exams/{self.exam.id}/", {"last_date": (timezone.localdate() + datetime.timedelta(days=5)).isoformat()})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIsNotNone(self.client.get("/api/v1/stre/admin/dashboard/").data["open_exam"])


class StreEmailSettingsTests(StreBase):
    def test_email_status_and_test_mail(self):
        self.client.force_authenticate(self.stre_admin)
        status = self.client.get("/api/v1/stre/admin/email/").data
        self.assertIn("mode", status)
        res = self.client.post("/api/v1/stre/admin/email/", {"to": "someone@example.com"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(mail.outbox[-1].to, ["someone@example.com"])
        self.assertEqual(self.client.post("/api/v1/stre/admin/email/", {"to": "bad"}).status_code, 400)

    def test_school_admin_cannot_use_email_tools(self):
        school = make_school("z")
        self.client.force_authenticate(school["admin"])
        self.assertEqual(self.client.get("/api/v1/stre/admin/email/").status_code, 403)


class StreAutoAdmitCardTests(StreBase):
    """Paid registrations ke liye admit card sirf manual issue/send."""

    def setUp(self):
        super().setUp()
        self.exam.auto_admit_card = True
        self.exam.save()

    def test_admin_verifies_upi_and_admit_card_is_emailed(self):
        token = self.register().data["access_token"]
        self.assertIn("not confirmed yet", mail.outbox[-1].subject.lower())  # bina payment confirm nahi
        self.client.post("/api/v1/stre/pay/manual/", {"token": token, "reference": "UTR999888777"})
        reg = StreRegistration.objects.get()
        mail.outbox.clear()
        self.client.force_authenticate(self.stre_admin)
        res = self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {})
        self.assertEqual(res.data["status"], "paid")
        self.assertEqual(res.data["roll_no"], self.roll1)
        subjects = [m.subject for m in mail.outbox]
        self.assertTrue(any("payment confirmed" in s.lower() for s in subjects), subjects)
        reg.refresh_from_db()
        self.assertIsNone(reg.admit_card_sent_at)

    def test_free_exam_gets_admit_card_on_registration(self):
        self.exam.fee = 0
        self.exam.save()
        res = self.register()
        self.assertEqual(res.data["status"], "paid")
        self.assertTrue(res.data["roll_no"])
        self.assertFalse(any("admit card" in m.subject.lower() for m in mail.outbox))

    @override_settings(RAZORPAY_KEY_ID="rzp_test_x", RAZORPAY_KEY_SECRET="secret123")
    def test_online_payment_auto_admit_card(self):
        token = self.register().data["access_token"]
        with mock.patch("apps.stre.payments.create_order", return_value="order_Z"):
            self.client.post("/api/v1/stre/pay/order/", {"token": token})
        sig = hmac.new(b"secret123", b"order_Z|pay_9", hashlib.sha256).hexdigest()
        mail.outbox.clear()
        payload = {"token": token, "razorpay_order_id": "order_Z", "razorpay_payment_id": "pay_9", "razorpay_signature": sig}
        res = self.client.post("/api/v1/stre/pay/verify/", payload)
        self.assertEqual(res.data["status"], "paid")
        self.assertTrue(res.data["roll_no"])
        duplicate = self.client.post("/api/v1/stre/pay/verify/", payload)
        self.assertEqual(duplicate.data["status"], "paid")
        self.assertEqual(sum("payment confirmed" in message.subject.lower() for message in mail.outbox), 1)
        registration = StreRegistration.objects.get()
        self.assertEqual(StreEmailLog.objects.filter(registration=registration, kind=StreEmailLog.Kind.PAYMENT).count(), 1)


@override_settings(PHONEPE_CLIENT_ID="pp_client", PHONEPE_CLIENT_SECRET="pp_secret", PHONEPE_ENV="sandbox",
                   PHONEPE_WEBHOOK_USERNAME="hook_user", PHONEPE_WEBHOOK_PASSWORD="hook_pass",
                   CASHFREE_APP_ID="cf_app", CASHFREE_SECRET_KEY="cfsk_ma_test_secret", CASHFREE_ENV="sandbox")
class StrePhonePeTests(StreBase):
    """PhonePe set ho to wahi pehle (Cashfree keys hone par bhi)."""

    def start(self):
        token = self.register().data["access_token"]
        with mock.patch("apps.stre.payments.create_phonepe_order", return_value=("STRE_STRE26000001_1", "https://mercury.phonepe.com/pay/abc")) as create:
            order = self.client.post("/api/v1/stre/pay/order/", {"token": token}).data
        return token, order, create

    def test_public_info_and_order_use_phonepe(self):
        self.assertEqual(self.client.get("/api/v1/stre/public/").data["payment"]["provider"], "phonepe")
        token, order, create = self.start()
        self.assertEqual(order, {"provider": "phonepe", "order_id": "STRE_STRE26000001_1", "redirect_url": "https://mercury.phonepe.com/pay/abc"})
        self.assertIn("/stre/status?order={order_id}#token=", create.call_args.kwargs["return_url"])
        reg = StreRegistration.objects.get()
        self.assertEqual((reg.payment_method, reg.gateway_order_id, reg.payment_attempts), ("phonepe", "STRE_STRE26000001_1", 1))

    def test_verify_pending_then_paid(self):
        token, _, _ = self.start()
        with mock.patch("apps.stre.payments.fetch_phonepe_payment", return_value=("ACTIVE", "", 0.0)):
            self.assertEqual(self.client.post("/api/v1/stre/pay/verify/", {"token": token, "order_id": "STRE_STRE26000001_1"}).status_code, 400)
        with mock.patch("apps.stre.payments.fetch_phonepe_payment", return_value=("PAID", "T2412", 200.0)):
            res = self.client.post("/api/v1/stre/pay/verify/", {"token": token, "order_id": "STRE_STRE26000001_1"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["status"], res.data["payment_method"]), ("paid", "phonepe"))
        self.assertEqual(StreRegistration.objects.get().gateway_payment_id, "T2412")

    def test_short_amount_or_other_order_rejected(self):
        token, _, _ = self.start()
        with mock.patch("apps.stre.payments.fetch_phonepe_payment", return_value=("PAID", "T1", 1.0)):
            self.assertEqual(self.client.post("/api/v1/stre/pay/verify/", {"token": token, "order_id": "STRE_STRE26000001_1"}).status_code, 400)
            self.assertEqual(self.client.post("/api/v1/stre/pay/verify/", {"token": token, "order_id": "OTHER"}).status_code, 400)
        self.assertEqual(StreRegistration.objects.get().status, "payment_pending")

    def test_webhook_needs_sha256_of_username_password(self):
        self.start()
        body = {"event": "checkout.order.completed", "payload": {"merchantOrderId": "STRE_STRE26000001_1", "state": "COMPLETED"}}
        bad = self.client.post("/api/v1/stre/pay/phonepe-webhook/", body, format="json", HTTP_AUTHORIZATION="nope")
        self.assertEqual(bad.status_code, 400)
        auth = hashlib.sha256(b"hook_user:hook_pass").hexdigest()
        # Payload par bharosa nahi: status API jo kahe wahi maana jata hai.
        with mock.patch("apps.stre.payments.fetch_phonepe_payment", return_value=("PAID", "T9", 200.0)) as fetch:
            ok = self.client.post("/api/v1/stre/pay/phonepe-webhook/", body, format="json", HTTP_AUTHORIZATION=auth)
        self.assertEqual(ok.status_code, 200)
        fetch.assert_called_once_with("STRE_STRE26000001_1")
        self.assertEqual(StreRegistration.objects.get().status, "paid")

    def test_status_page_picks_up_payment_without_browser_callback(self):
        from django.core.cache import cache as _cache
        token, _, _ = self.start()
        _cache.clear()
        with mock.patch("apps.stre.payments.fetch_phonepe_payment", return_value=("PAID", "T77", 200.0)):
            res = self.client.post("/api/v1/stre/status/", {"token": token})
        self.assertEqual(res.data["status"], "paid")

    def test_fetch_maps_phonepe_order_states(self):
        from apps.stre import payments
        done = {"state": "COMPLETED", "amount": 20000, "paymentDetails": [{"state": "FAILED", "transactionId": "X"}, {"state": "COMPLETED", "transactionId": "OM1", "amount": 20000}]}
        with mock.patch("apps.core.phonepe.order_status", return_value=done):
            self.assertEqual(payments.fetch_phonepe_payment("o"), ("PAID", "OM1", 200.0))
        with mock.patch("apps.core.phonepe.order_status", return_value={"state": "PENDING", "amount": 20000}):
            self.assertEqual(payments.fetch_phonepe_payment("o")[0], "ACTIVE")
        with mock.patch("apps.core.phonepe.order_status", return_value={"state": "FAILED", "amount": 20000}):
            self.assertEqual(payments.fetch_phonepe_payment("o")[0], "FAILED")
        with mock.patch("apps.core.phonepe.order_status", return_value=None):
            self.assertEqual(payments.fetch_phonepe_payment("o")[0], "ACTIVE")


@override_settings(CASHFREE_APP_ID="cf_app", CASHFREE_SECRET_KEY="cfsk_ma_test_secret", CASHFREE_ENV="sandbox")
class StreCashfreeTests(StreBase):
    def start(self):
        token = self.register().data["access_token"]
        with mock.patch("apps.stre.payments.create_cashfree_order", return_value=("STRE26000001_1", "session_abc")) as create:
            order = self.client.post("/api/v1/stre/pay/order/", {"token": token}).data
        return token, order, create

    def test_public_info_shows_cashfree(self):
        info = self.client.get("/api/v1/stre/public/").data["payment"]
        self.assertEqual(info["provider"], "cashfree")
        self.assertEqual(info["cashfree_mode"], "sandbox")

    def test_order_then_verify_paid(self):
        token, order, create = self.start()
        self.assertEqual(order["provider"], "cashfree")
        self.assertEqual(order["payment_session_id"], "session_abc")
        self.assertIn("cf_order={order_id}", create.call_args.kwargs["return_url"])
        with mock.patch("apps.stre.payments.fetch_cashfree_payment", return_value=("ACTIVE", "", 200.0)):
            self.assertEqual(self.client.post("/api/v1/stre/pay/verify/", {"token": token, "cf_order_id": "STRE26000001_1"}).status_code, 400)
        mail.outbox.clear()
        with mock.patch("apps.stre.payments.fetch_cashfree_payment", return_value=("PAID", "987654", 200.0)):
            res = self.client.post("/api/v1/stre/pay/verify/", {"token": token, "cf_order_id": "STRE26000001_1"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "paid")
        self.assertEqual(res.data["payment_method"], "cashfree")
        roll = res.data["roll_no"]
        self.assertRegex(roll, r"^\d{8}$")  # payment hote hi roll number
        self.assertTrue(any(roll in m.body for m in mail.outbox))  # confirmation mail me roll no
        self.assertTrue(any("payment confirmed" in m.subject.lower() for m in mail.outbox))
        duplicate = self.client.post("/api/v1/stre/pay/verify/", {"token": token, "cf_order_id": "STRE26000001_1"})
        self.assertEqual(duplicate.data["status"], "paid")
        self.assertEqual(sum("payment confirmed" in message.subject.lower() for message in mail.outbox), 1)

    def test_wrong_order_or_short_amount_rejected(self):
        token, _, _ = self.start()
        with mock.patch("apps.stre.payments.fetch_cashfree_payment", return_value=("PAID", "1", 200.0)):
            self.assertEqual(self.client.post("/api/v1/stre/pay/verify/", {"token": token, "cf_order_id": "OTHER_ORDER"}).status_code, 400)
        with mock.patch("apps.stre.payments.fetch_cashfree_payment", return_value=("PAID", "1", 1.0)):
            self.assertEqual(self.client.post("/api/v1/stre/pay/verify/", {"token": token, "cf_order_id": "STRE26000001_1"}).status_code, 400)
        self.assertEqual(StreRegistration.objects.get().status, "payment_pending")

    def test_webhook_signature(self):
        token, _, _ = self.start()
        import json as _json
        body = _json.dumps({"type": "PAYMENT_SUCCESS_WEBHOOK", "data": {"order": {"order_id": "STRE26000001_1"}}}).encode()
        bad = self.client.post("/api/v1/stre/pay/cashfree-webhook/", body, content_type="application/json", HTTP_X_WEBHOOK_TIMESTAMP="1", HTTP_X_WEBHOOK_SIGNATURE="nope")
        self.assertEqual(bad.status_code, 400)
        sig = base64.b64encode(hmac.new(b"cfsk_ma_test_secret", b"1" + body, hashlib.sha256).digest()).decode()
        with mock.patch("apps.stre.payments.fetch_cashfree_payment", return_value=("PAID", "555", 200.0)):
            ok = self.client.post("/api/v1/stre/pay/cashfree-webhook/", body, content_type="application/json", HTTP_X_WEBHOOK_TIMESTAMP="1", HTTP_X_WEBHOOK_SIGNATURE=sig)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(StreRegistration.objects.get().status, "paid")


    def test_paid_on_cashfree_is_picked_up_without_browser_callback(self):
        """UPI app / browser band: verify call nahi aayi, phir bhi status page / admin sync se confirm."""
        from django.core.cache import cache as _cache
        token, _, _ = self.start()
        _cache.clear()
        with mock.patch("apps.stre.payments.fetch_cashfree_payment", return_value=("PAID", "777", 200.0)):
            res = self.client.post("/api/v1/stre/status/", {"token": token})
        self.assertEqual(res.data["status"], "paid")
        self.assertEqual(StreRegistration.objects.get().gateway_payment_id, "777")

    def test_admin_check_and_sync_payments(self):
        token, _, _ = self.start()
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        with mock.patch("apps.stre.payments.fetch_cashfree_payment", return_value=("ACTIVE", "", 200.0)):
            self.assertEqual(self.client.post(f"/api/v1/stre/admin/registrations/{reg.pk}/check-payment/").status_code, 400)
        with mock.patch("apps.stre.payments.fetch_cashfree_payment", return_value=("PAID", "888", 200.0)):
            res = self.client.post("/api/v1/stre/admin/registrations/sync-payments/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["confirmed"], [reg.registration_no])
        reg.refresh_from_db()
        self.assertEqual(reg.status, "paid")

    @override_settings(STRE_PAYMENT_FORM_URL="https://payments.cashfree.com/forms?code=oshitech-stre")
    def test_payment_link_only_hides_online_checkout(self):
        info = self.client.get("/api/v1/stre/public/").data["payment"]
        self.assertFalse(info["online"])
        self.assertTrue(info["form_url"])
        token = self.register().data["access_token"]
        self.assertEqual(self.client.post("/api/v1/stre/pay/order/", {"token": token}).status_code, 400)
        with override_settings(STRE_PAYMENT_MODE="both"):
            self.assertTrue(self.client.get("/api/v1/stre/public/").data["payment"]["online"])

    @override_settings(STRE_PAYMENT_FORM_URL="https://payments.cashfree.com/forms?code=oshitech-stre", STRE_PAYMENT_MODE="online")
    def test_online_mode_is_fully_automatic(self):
        """Sirf online checkout: link / UPI / manual Payment ID band; pending payment kisi ke click ke bina confirm."""
        from django.core.cache import cache as _cache
        info = self.client.get("/api/v1/stre/public/").data["payment"]
        self.assertTrue(info["online"])
        self.assertEqual((info["form_url"], info["upi_id"]), ("", ""))
        token, _, _ = self.start()
        self.assertEqual(self.client.post("/api/v1/stre/pay/manual/", {"token": token, "reference": "5114919280"}).status_code, 400)
        _cache.clear()
        with mock.patch("apps.stre.payments.fetch_cashfree_payment", return_value=("PAID", "4242", 200.0)):
            self.client.get("/api/v1/stre/public/")  # koi bhi visitor -> background sync
        self.assertEqual(StreRegistration.objects.get().status, "paid")

class StrePaymentLinkTests(StreBase):
    @override_settings(STRE_PAYMENT_FORM_URL="https://payments.cashfree.com/forms?code=oshitech-stre")
    def test_payment_link_shown_and_payment_id_verified_by_admin(self):
        info = self.client.get("/api/v1/stre/public/").data["payment"]
        self.assertEqual(info["form_url"], "https://payments.cashfree.com/forms?code=oshitech-stre")
        token = self.register().data["access_token"]
        res = self.client.post("/api/v1/stre/pay/manual/", {"token": token, "reference": "5114919280"})
        self.assertEqual(res.data["status"], "payment_submitted")
        self.assertEqual(res.data["payment_method"], "manual")
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {}).data["status"], "paid")

    @override_settings(STRE_PAYMENT_FORM_URL="http://insecure.example/form")
    def test_non_https_link_hidden(self):
        self.assertEqual(self.client.get("/api/v1/stre/public/").data["payment"]["form_url"], "")


class StreBulkEmailAndPaymentFailureTests(StreBase):
    def paid_regs(self, n):
        regs = []
        for i in range(n):
            self.register(email=f"c{i}@example.com", mobile=f"98765432{i:02d}")
        for reg in StreRegistration.objects.all():
            reg.mark_paid("manual", f"UTR{reg.pk.hex[:8]}")
            regs.append(reg)
        return regs

    def test_roll_number_differs_from_registration_number(self):
        reg = self.paid_regs(1)[0]
        self.client.force_authenticate(self.stre_admin)
        res = self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/issue-admit-card/", {"send": "false"})
        self.assertTrue(res.data["roll_no"].isdigit())
        self.assertNotEqual(res.data["roll_no"], res.data["registration_no"])
        self.assertTrue(res.data["registration_no"].startswith("STRE26-"))

    def test_one_click_admit_cards_to_all_and_failed_resend(self):
        self.paid_regs(3)
        self.client.force_authenticate(self.stre_admin)
        mail.outbox.clear()
        with mock.patch("apps.stre.emails._send", side_effect=[(True, ""), (False, "SMTP timeout"), (True, "")]):
            res = self.client.post("/api/v1/stre/admin/bulk-email/", {"exam": str(self.exam.id), "kind": "admit_card"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["issued"], 3)
        self.assertEqual(res.data["queued"], 3)
        summary = self.client.get(f"/api/v1/stre/admin/email-logs/summary/?batch={res.data['batch']}").data
        self.assertEqual((summary["sent"], summary["failed"]), (2, 1))
        failed = self.client.get("/api/v1/stre/admin/email-logs/?status=failed").data["results"]
        self.assertEqual(failed[0]["error"], "SMTP timeout")
        self.assertEqual(self.client.get("/api/v1/stre/admin/registrations/stats/").data["email_failed"], 1)
        resent = self.client.post(f"/api/v1/stre/admin/email-logs/{failed[0]['id']}/resend/")
        self.assertEqual(resent.status_code, 200, resent.data)
        self.assertEqual(self.client.get("/api/v1/stre/admin/email-logs/?status=failed").data["count"], 0)

    def test_announcement_to_everyone(self):
        self.paid_regs(2)
        self.client.force_authenticate(self.stre_admin)
        mail.outbox.clear()
        bad = self.client.post("/api/v1/stre/admin/bulk-email/", {"exam": str(self.exam.id), "kind": "announcement", "subject": "", "message": ""})
        self.assertEqual(bad.status_code, 400)
        res = self.client.post("/api/v1/stre/admin/bulk-email/", {"exam": str(self.exam.id), "kind": "announcement", "subject": "Exam centre changed", "message": "The exam will be held in Hall B.\nReach by 9 AM."})
        self.assertEqual(res.data["queued"], 2)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[0].subject, "Oshitech STRE | Exam centre changed")
        self.assertIn("Hall B", mail.outbox[0].alternatives[0][0])

    def test_resend_failed_all(self):
        self.paid_regs(2)
        self.client.force_authenticate(self.stre_admin)
        with mock.patch("apps.stre.emails._send", return_value=(False, "Auth error")):
            self.client.post("/api/v1/stre/admin/bulk-email/", {"exam": str(self.exam.id), "kind": "admit_card"})
        self.assertEqual(self.client.get("/api/v1/stre/admin/email-logs/summary/?status=failed").data["total"], 2)
        res = self.client.post("/api/v1/stre/admin/email-logs/resend-failed/", {"exam": str(self.exam.id)})
        self.assertEqual(res.data["queued"], 2)
        self.assertEqual(self.client.get("/api/v1/stre/admin/email-logs/summary/").data["failed"], 0)

    def test_payment_failure_recorded_and_retry_possible(self):
        token = self.register().data["access_token"]
        res = self.client.post("/api/v1/stre/pay/failed/", {"token": token, "reason": "Payment failed at bank"})
        self.assertEqual(res.data["last_payment_status"], "failed")
        self.assertEqual(res.data["status"], "payment_pending")
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.get("/api/v1/stre/admin/registrations/?payment_issue=failed").data["count"], 1)
        self.assertEqual(self.client.get("/api/v1/stre/admin/registrations/stats/").data["payment_failed"], 1)

    def test_school_admin_cannot_bulk_email(self):
        school = make_school("q")
        self.client.force_authenticate(school["admin"])
        self.assertEqual(self.client.post("/api/v1/stre/admin/bulk-email/", {"exam": str(self.exam.id), "kind": "admit_card"}).status_code, 403)


class StreCeleryTaskTests(StreBase):
    def test_bulk_email_is_queued_outside_sync_mode(self):
        self.register()
        reg = StreRegistration.objects.get(email="riya@example.com")
        entry = StreEmailLog.objects.create(
            registration=reg, kind=StreEmailLog.Kind.ANNOUNCEMENT,
            to_email="riya@example.com",
        )
        with override_settings(STRE_EMAIL_SYNC=False), mock.patch(
            "apps.stre.tasks.process_stre_email_logs.delay"
        ) as enqueue:
            from apps.stre.views import run_email_job

            run_email_job([entry.pk])
        enqueue.assert_called_once_with([str(entry.pk)])
        entry.refresh_from_db()
        self.assertEqual(entry.status, StreEmailLog.Status.QUEUED)

    def test_email_task_processes_in_background_mode(self):
        from apps.stre.tasks import process_stre_email_logs

        with mock.patch("apps.stre.views._process_email_logs") as process:
            process_stre_email_logs.run(["email-log-id"])
        process.assert_called_once_with(["email-log-id"], background=True)

    def test_bulk_email_queue_failure_marks_logs_failed(self):
        self.register()
        reg = StreRegistration.objects.get(email="riya@example.com")
        entry = StreEmailLog.objects.create(
            registration=reg, kind=StreEmailLog.Kind.ANNOUNCEMENT,
            to_email="riya@example.com",
        )
        from apps.stre.views import run_email_job

        with override_settings(STRE_EMAIL_SYNC=False), mock.patch(
            "apps.stre.tasks.process_stre_email_logs.delay", side_effect=ConnectionError("Redis offline")
        ), self.assertRaises(ValidationError):
            run_email_job([entry.pk])
        entry.refresh_from_db()
        self.assertEqual(entry.status, StreEmailLog.Status.FAILED)
        self.assertIn("Redis offline", entry.error)

    def test_payment_task_runs_guarded_background_worker(self):
        from apps.stre import tasks

        with mock.patch("apps.stre.tasks.payments.gateway_enabled", return_value=True), mock.patch(
            "apps.stre.views._auto_sync_worker"
        ) as worker:
            tasks.sync_stre_payments.run()
        worker.assert_called_once_with(background=True)
        self.assertIsNone(cache.get("stre-auto-sync"))


class StreAdminEditTests(StreBase):
    def test_admin_corrects_details(self):
        self.register()
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        res = self.client.patch(f"/api/v1/stre/admin/registrations/{reg.id}/", {
            "first_name": "Riyaa", "mobile": "+91 91234 56780", "father_name": "Mohan Lal Verma",
            "gender": "other", "caste_category": "gen_ews", "state_code": "28", "interests": ["Robotics"],
        }, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(sorted(res.data["changed_fields"]), ["caste_category", "father_name", "first_name", "gender", "interests", "mobile", "state_code"])
        reg.refresh_from_db()
        self.assertEqual((reg.first_name, reg.mobile, reg.interests), ("Riyaa", "9123456780", ["Robotics"]))
        self.assertEqual((reg.gender, reg.caste_category, reg.state_code), ("other", "gen_ews", "28"))
        from apps.core.models import AuditLog
        self.assertTrue(AuditLog.objects.filter(action="stre_registration_edited").exists())

    def test_admin_can_save_legacy_registration_with_blank_demographics(self):
        self.register()
        reg = StreRegistration.objects.get()
        StreRegistration.objects.filter(pk=reg.pk).update(gender="", caste_category="", state_code="")
        self.client.force_authenticate(self.stre_admin)

        response = self.client.patch(
            f"/api/v1/stre/admin/registrations/{reg.id}/",
            {"gender": "", "caste_category": "", "state_code": ""},
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)

    def test_validation_and_duplicates(self):
        self.register()
        self.register(email="other@example.com", mobile="9123456789")
        reg = StreRegistration.objects.get(email="riya@example.com")
        self.client.force_authenticate(self.stre_admin)
        bad = self.client.patch(f"/api/v1/stre/admin/registrations/{reg.id}/", {"first_name": "R2", "mobile": "123"}, format="json")
        self.assertEqual(bad.status_code, 400)
        self.assertIn("first_name", bad.data)
        self.assertIn("mobile", bad.data)
        dup = self.client.patch(f"/api/v1/stre/admin/registrations/{reg.id}/", {"email": "other@example.com"}, format="json")
        self.assertIn("email", dup.data)

    def test_number_only_edit_validates_existing_and_legacy_aadhaar(self):
        self.register()
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        url = f"/api/v1/stre/admin/registrations/{reg.id}/"
        for proof_type in ("aadhaar", ""):
            with self.subTest(proof_type=proof_type):
                reg.id_proof_type = proof_type
                reg.save(update_fields=["id_proof_type"])
                response = self.client.patch(url, {"id_proof_number": "abc"}, format="json")
                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn("id_proof_number", response.data)
                reg.refresh_from_db()
                self.assertEqual(reg.aadhaar_last4, "9012")

    def test_photo_aadhaar_update_and_admit_card_resend(self):
        self.register()
        reg = StreRegistration.objects.get()
        reg.mark_paid("manual", "UTR11223344")
        self.client.force_authenticate(self.stre_admin)
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/issue-admit-card/", {"send": "false"})
        mail.outbox.clear()
        res = self.client.patch(f"/api/v1/stre/admin/registrations/{reg.id}/", {"last_name": "Sharma", "aadhaar_number": "999988887777", "photo": image("new.png"), "resend_admit_card": "true"}, format="multipart")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["admit_card_resent"])
        self.assertEqual(len(mail.outbox), 1)
        reg.refresh_from_db()
        self.assertEqual((reg.last_name, reg.aadhaar_last4), ("Sharma", "7777"))
        self.assertIn("Sharma", self.admit(reg.access_token).data["full_name"])

    def test_others_cannot_edit(self):
        self.register()
        reg = StreRegistration.objects.get()
        school = make_school("e")
        self.client.force_authenticate(school["admin"])
        self.assertEqual(self.client.patch(f"/api/v1/stre/admin/registrations/{reg.id}/", {"first_name": "Hack"}, format="json").status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.patch(f"/api/v1/stre/admin/registrations/{reg.id}/", {"first_name": "Hack"}, format="json").status_code, 401)


class StreSupportNoticeDeleteTests(StreBase):
    def test_candidate_raises_support_and_admin_replies(self):
        reg_no = self.register().data["registration_no"]
        mail.outbox.clear()
        bad = self.client.post("/api/v1/stre/support/", {"name": "R", "email": "x", "mobile": "12", "category": "correction", "subject": "a", "message": "short", **self.captcha()})
        self.assertEqual(bad.status_code, 400)
        for f in ("name", "email", "mobile", "subject", "message"):
            self.assertIn(f, bad.data)
        res = self.client.post("/api/v1/stre/support/", {"name": "Riya Verma", "email": "riya@example.com", "mobile": "9876543210", "registration_no": reg_no.lower(), "category": "correction", "subject": "Wrong father name", "message": "My father's name is spelled wrong, please correct it.", **self.captcha()})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data["ticket_no"].startswith("STRE-T"))
        self.assertIn("received", mail.outbox[-1].subject)
        self.client.force_authenticate(self.stre_admin)
        tickets = self.client.get("/api/v1/stre/admin/support/?status=open").data
        self.assertEqual(tickets["count"], 1)
        t = tickets["results"][0]
        self.assertEqual(t["linked_candidate"], "Riya Verma")
        mail.outbox.clear()
        upd = self.client.patch(f"/api/v1/stre/admin/support/{t['id']}/", {"status": "resolved", "admin_reply": "Corrected. Please check your status page."}, format="json")
        self.assertEqual(upd.status_code, 200, upd.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(t["ticket_no"], mail.outbox[0].subject)
        self.assertEqual(self.client.get("/api/v1/stre/admin/support/counts/").data["resolved"], 1)

    def test_notices_public_and_admin_only(self):
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.post("/api/v1/stre/admin/notices/", {"title": "Admit cards from 10 Dec", "body": "Check email."}, format="json").status_code, 201)
        self.client.post("/api/v1/stre/admin/notices/", {"title": "Hidden", "is_active": False}, format="json")
        self.client.force_authenticate(None)
        titles = [n["title"] for n in self.client.get("/api/v1/stre/notices/").data]
        self.assertEqual(titles, ["Admit cards from 10 Dec"])
        self.assertEqual(self.client.get("/api/v1/public-notices/").data["stre_notices"][0]["title"], "Admit cards from 10 Dec")
        school = make_school("n")
        self.client.force_authenticate(school["admin"])
        self.assertEqual(self.client.post("/api/v1/stre/admin/notices/", {"title": "x"}, format="json").status_code, 403)

    def test_notice_pdf_public_while_active(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.force_authenticate(self.stre_admin)
        pdf = SimpleUploadedFile("syllabus.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        res = self.client.post("/api/v1/stre/admin/notices/", {"title": "Syllabus", "attachment": pdf}, format="multipart")
        self.assertEqual(res.status_code, 201, res.data)
        url = res.data["attachment_url"]
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/v1/stre/notices/").data[0]["attachment_url"], url)
        self.assertEqual(self.client.get("/api/v1/public-notices/").data["stre_notices"][0]["attachment_url"], url)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_authenticate(self.stre_admin)
        self.client.patch(f"/api/v1/stre/admin/notices/{res.data['id']}/", {"is_active": False}, format="json")
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_admin_deletes_registration(self):
        self.register()
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.delete(f"/api/v1/stre/admin/registrations/{reg.id}/").status_code, 204)
        self.assertFalse(StreRegistration.objects.exists())
        from apps.core.models import AuditLog
        self.assertTrue(AuditLog.objects.filter(action="stre_registration_deleted").exists())
        school = make_school("d")
        self.register()
        self.client.force_authenticate(school["admin"])
        self.assertEqual(self.client.delete(f"/api/v1/stre/admin/registrations/{StreRegistration.objects.get().id}/").status_code, 403)


class StreOtpCaptchaTests(StreBase):
    def test_registration_needs_verified_email(self):
        self.assertIn("email", self.register(email_token="").data)
        other = make_email_token("someone.else@example.com")
        self.assertIn("email", self.register(email_token=other).data)

    def test_otp_flow(self):
        mail.outbox.clear()
        res = self.client.post("/api/v1/stre/otp/send/", {"email": "Riya@Example.com", **self.captcha()})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(mail.outbox), 1)
        code_match = re.search(r"\b(\d{6})\b", mail.outbox[0].subject)
        self.assertIsNotNone(code_match)
        code = code_match.group(1)
        # turant dobara nahi
        self.assertEqual(self.client.post("/api/v1/stre/otp/send/", {"email": "riya@example.com", **self.captcha()}).status_code, 400)
        wrong = self.client.post("/api/v1/stre/otp/verify/", {"email": "riya@example.com", "code": "000000" if code != "000000" else "111111"})
        self.assertIn("attempt", str(wrong.data["code"]))
        ok = self.client.post("/api/v1/stre/otp/verify/", {"email": "riya@example.com", "code": code})
        self.assertEqual(ok.status_code, 200, ok.data)
        res = self.register(email_token=ok.data["email_token"])
        self.assertEqual(res.status_code, 201, res.data)
        # registered email par dobara OTP nahi
        self.assertEqual(self.client.post("/api/v1/stre/otp/send/", {"email": "riya@example.com", **self.captcha()}).status_code, 400)

    def test_otp_send_has_its_own_tight_throttle(self):
        url = "/api/v1/stre/otp/send/"
        for i in range(6):
            res = self.client.post(url, {"email": f"student{i}@example.com", **self.captcha()})
            self.assertEqual(res.status_code, 200, res.data)
        for _ in range(4):
            self.client.post(url, {"email": "student0@example.com", **self.captcha()})
        res = self.client.post(url, {"email": "Student0@example.com", **self.captcha()})
        self.assertEqual(res.status_code, 429, res.data)

    def test_too_many_wrong_otp(self):
        self.client.post("/api/v1/stre/otp/send/", {"email": "x@example.com", **self.captcha()})
        code = re.search(r"\b(\d{6})\b", mail.outbox[-1].subject).group(1)
        bad = "000000" if code != "000000" else "111111"
        for _ in range(5):
            self.client.post("/api/v1/stre/otp/verify/", {"email": "x@example.com", "code": bad})
        self.assertEqual(self.client.post("/api/v1/stre/otp/verify/", {"email": "x@example.com", "code": code}).status_code, 400)

    def test_captcha_required_and_single_use(self):
        reg_no = self.register().data["registration_no"]
        res = self.client.get("/api/v1/stre/captcha/")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["svg"].startswith("<svg"))
        self.assertNotIn("<text", res.data["svg"])
        body = {"registration_no": reg_no, "date_of_birth": "2010-08-15"}
        self.assertIn("captcha", self.client.post("/api/v1/stre/status/", body).data)
        c = self.captcha()
        self.assertIn("captcha", self.client.post("/api/v1/stre/status/", {**body, "captcha_id": c["captcha_id"], "captcha": "WRONG", "turnstile_token": c["turnstile_token"]}).data)
        # wahi captcha dobara nahi chalta
        self.assertIn("captcha", self.client.post("/api/v1/stre/status/", {**body, **c}).data)
        self.assertIn("captcha", self.client.post("/api/v1/stre/status/", {**body, **self.captcha(), "turnstile_token": "wrong-token"}).data)
        self.assertEqual(self.client.post("/api/v1/stre/status/", {**body, **self.captcha()}).status_code, 200)

    def test_admit_card_email_has_ticket_and_photo(self):
        self.register()
        reg = StreRegistration.objects.get()
        reg.mark_paid("manual", "UTR55667788")
        self.client.force_authenticate(self.stre_admin)
        mail.outbox.clear()
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/issue-admit-card/", {"send": "true"})
        msg = mail.outbox[-1]
        html = msg.alternatives[0][0]
        self.assertIn("cid:candidate-photo", html)
        self.assertIn("Roll number", html)
        self.assertTrue(any(getattr(a, "get", lambda *_: None)("Content-ID") == "<candidate-photo>" for a in msg.attachments))


class StreSchoolAddressTests(StreBase):
    def test_school_and_address_required_and_saved(self):
        bad = self.register(school_name="", address="Varanasi")
        self.assertEqual(bad.status_code, 400)
        self.assertIn("school_name", bad.data)
        self.assertIn("address", bad.data)
        ok = self.register(exam_mode="online")
        self.assertEqual(ok.status_code, 201, ok.data)
        reg = StreRegistration.objects.get()
        self.assertEqual(reg.school_name, "Kendriya Vidyalaya BHU")
        self.client.force_authenticate(self.stre_admin)
        detail = self.client.get(f"/api/v1/stre/admin/registrations/{reg.id}/").data
        self.assertEqual(detail["address"], "12 Lanka Road, Varanasi 221005")
        res = self.client.patch(f"/api/v1/stre/admin/registrations/{reg.id}/", {"school_name": "DPS Varanasi"}, format="json")
        self.assertEqual(res.data["school_name"], "DPS Varanasi")
        self.assertNotIn("DPS Varanasi", self.client.get("/api/v1/stre/admin/registrations/export/").content.decode("utf-8"))  # unpaid: confirm nahi
        self.assertIn("DPS Varanasi", self.client.get("/api/v1/stre/admin/registrations/export/?status=payment_pending").content.decode("utf-8"))



class StreUnpaidVisibleTests(StreBase):
    def test_unpaid_registration_stays_in_admin_list_online_or_offline(self):
        for mode in ("online", "offline"):
            self.register(exam_mode=mode, email=f"{mode}@example.com", mobile="9876500001" if mode == "online" else "9876500002")
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.get("/api/v1/stre/admin/registrations/").data["count"], 2)
        stats = self.client.get("/api/v1/stre/admin/registrations/stats/").data
        self.assertEqual((stats["total"], stats["by_status"]["payment_pending"]), (2, 2))
        dash = self.client.get("/api/v1/stre/admin/dashboard/").data
        self.assertEqual((dash["registrations"], dash["today"], dash["payment_pending"]), (2, 2, 2))
        # Export (exam list) leaves out the unfinished online attempt only.
        csv = self.client.get("/api/v1/stre/admin/registrations/export/").content.decode("utf-8")
        self.assertEqual(csv.count("offline@example.com"), 1)
        self.assertNotIn("online@example.com", csv.replace("offline@example.com", ""))

class StreClassLevelTests(StreBase):
    def test_registration_starts_at_class_three(self):
        for level in ("1", "2"):
            self.assertIn("class_level", self.register(class_level=level).data)
        response = self.register(class_level="3")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(StreRegistration.objects.get().class_level, "3")

    def test_class_required_and_shown(self):
        self.assertIn("class_level", self.register(class_level="").data)
        self.assertIn("class_level", self.register(class_level="13").data)
        self.register()
        reg = StreRegistration.objects.get()
        self.assertEqual(reg.class_level, "8")
        reg.mark_paid("manual", "UTR99001122")
        self.client.force_authenticate(self.stre_admin)
        mail.outbox.clear()
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/issue-admit-card/", {"send": "true"})
        self.assertIn("Class 8", mail.outbox[-1].alternatives[0][0])
        self.client.force_authenticate(None)
        self.assertEqual(self.admit(reg.access_token).data["class_level"], "8")


class StreStuckPaidTests(StreBase):
    def test_paid_without_admit_card_gets_roll_no_but_no_auto_admit_card(self):
        """Stuck/closed 'paid' registrations get a roll number from the sync worker, but the
        admit card itself is never auto-issued — only an admin's explicit action issues it."""
        from apps.stre.views import _auto_sync_worker
        self.register()
        reg = StreRegistration.objects.get()
        StreRegistration.objects.filter(pk=reg.pk).update(status="paid", payment_method="cashfree", payment_reference="7056569957")
        mail.outbox.clear()
        _auto_sync_worker()
        reg.refresh_from_db()
        self.assertEqual(reg.status, "paid")
        self.assertTrue(reg.roll_no)
        self.assertFalse(any("admit card" in m.subject.lower() for m in mail.outbox))


class StreExamEngineTests(StreBase):
    """Online exam-taking: auto-grading, negative marking, floor-at-zero."""

    def setUp(self):
        super().setUp()
        today = timezone.localdate()
        self.exam.exam_date = today
        self.exam.online_window_start = datetime.time(0, 0)
        self.exam.online_window_end = datetime.time(23, 59)
        self.exam.online_duration_minutes = 90
        self.exam.online_exam_open = True
        self.exam.save()
        self.q1 = StreQuestion.objects.create(exam=self.exam, text="2 + 2 = ?", marks=Decimal("2"), order=1)
        self.q1_correct = StreQuestionOption.objects.create(question=self.q1, text="4", is_correct=True, order=1)
        self.q1_wrong = StreQuestionOption.objects.create(question=self.q1, text="5", order=2)
        self.q2 = StreQuestion.objects.create(exam=self.exam, text="3 + 3 = ?", marks=Decimal("3"), order=2)
        self.q2_correct = StreQuestionOption.objects.create(question=self.q2, text="6", is_correct=True, order=1)
        self.q2_wrong = StreQuestionOption.objects.create(question=self.q2, text="7", order=2)

    def _paid_online_token(self, checked=True):
        token = self.register(exam_mode="online").data["access_token"]
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {})
        self.client.force_authenticate(None)
        if checked:
            self.assertEqual(self.client.post("/api/v1/stre/exam/system-check/", {"token": token}).status_code, 200)
        return token

    def test_suspicious_activity_warnings_auto_submit_after_five(self):
        from apps.stre import exam_engine
        token = self._paid_online_token(checked=False)
        self.assertEqual(self.client.post("/api/v1/stre/exam/warning/", {"token": token, "kind": "no_face"}).status_code, 400)  # not started
        self.client.post("/api/v1/stre/exam/system-check/", {"token": token})
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.assertEqual(self.client.post("/api/v1/stre/exam/warning/", {"token": token, "kind": "dance"}).status_code, 400)
        session = StreExamSession.objects.get()
        with mock.patch.object(exam_engine, "WARNING_DEDUPE", datetime.timedelta(0)):
            for n in range(1, 6):
                r = self.client.post("/api/v1/stre/exam/warning/", {"token": token, "kind": "tab_switch"})
                self.assertEqual((r.status_code, r.data["warning_count"], r.data["status"]), (200, n, "in_progress"))
            self.assertEqual(r.data["max_warnings"], 5)
            last = self.client.post("/api/v1/stre/exam/warning/", {"token": token, "kind": "no_face"})
        self.assertEqual((last.data["status"], last.data["warning_count"]), ("auto_submitted", 6))
        session.refresh_from_db()
        self.assertIn("suspicious", session.auto_submit_reason)
        self.assertEqual(session.warnings[-1]["kind"], "no_face")
        self.client.force_authenticate(self.stre_admin)
        row = self.client.get("/api/v1/stre/admin/online-monitor/").data["results"][0]
        self.assertEqual((row["warning_count"], row["last_warning"], row["exam_state"]), (6, "no_face", "submitted"))

    def test_admin_extra_time_moves_current_section_and_total(self):
        self.q1.section = "Section A"
        self.q1.save(update_fields=["section"])
        self.q2.section = "Section B"
        self.q2.save(update_fields=["section"])
        self.exam.online_duration_minutes = 60
        self.exam.section_time_limits = {"Section A": 30, "Section B": 30}
        self.exam.save(update_fields=["online_duration_minutes", "section_time_limits"])
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        reg = StreRegistration.objects.get()
        before = StreExamSession.objects.get(registration=reg)
        self.client.force_authenticate(self.stre_admin)
        url = f"/api/v1/stre/admin/online-monitor/{reg.id}/extend/"
        self.assertEqual(self.client.post(url, {"minutes": 0}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"minutes": 10}, format="json").status_code, 200)
        after = StreExamSession.objects.get(registration=reg)
        self.assertEqual(after.ends_at - before.ends_at, datetime.timedelta(minutes=10))
        for old, new in zip(before.section_plan, after.section_plan):
            self.assertEqual(datetime.datetime.fromisoformat(new["ends_at"]) - datetime.datetime.fromisoformat(old["ends_at"]), datetime.timedelta(minutes=10))

    def test_answer_key_breakdown_objection_and_regrade(self):
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q1.id), "selected_option_id": str(self.q1_correct.id)})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q2.id), "selected_option_id": str(self.q2_wrong.id)})
        reg = StreRegistration.objects.get()
        from apps.stre import exam_engine
        exam_engine.grade_and_submit(StreExamSession.objects.get(registration=reg))
        reg.roll_no = "STRE26-0001"
        reg.save(update_fields=["roll_no"])
        self.exam.results_published = True
        self.exam.save(update_fields=["results_published"])
        result = self.client.post("/api/v1/stre/result/", {"token": token})
        self.assertEqual(result.status_code, 200, result.data)
        review = result.data["review"]
        self.assertEqual(sorted(q["status"] for q in review["questions"]), ["correct", "wrong"])
        self.assertEqual(sum(s["correct"] for s in review["sections"]), 1)
        wrong_q = next(q for q in review["questions"] if q["status"] == "wrong")
        body = {"roll_no": "STRE26-0001", "date_of_birth": "2010-08-15", "question_number": wrong_q["number"], "reason": "Both options look correct to me."}
        self.assertEqual(self.client.post("/api/v1/stre/result/objection/", body).status_code, 201)
        self.assertEqual(self.client.post("/api/v1/stre/result/objection/", body).status_code, 400)  # once per question
        self.assertTrue(next(q for q in self.client.post("/api/v1/stre/result/", {"token": token}).data["review"]["questions"] if q["number"] == wrong_q["number"])["objected"])
        # Exam cell accepts it: the candidate's option becomes the correct one, then re-grade.
        self.q2_correct.is_correct = False
        self.q2_correct.save(update_fields=["is_correct"])
        self.q2_wrong.is_correct = True
        self.q2_wrong.save(update_fields=["is_correct"])
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.post("/api/v1/stre/admin/results/regrade/", {"exam": str(self.exam.id)}).data["regraded"], 1)
        from apps.stre.models import StreResult
        self.assertEqual(StreResult.objects.get(registration=reg).marks, Decimal("5.00"))

    def test_duplicate_browser_signals_count_once(self):
        token = self._paid_online_token(checked=False)
        self.client.post("/api/v1/stre/exam/system-check/", {"token": token})
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        first = self.client.post("/api/v1/stre/exam/warning/", {"token": token, "kind": "tab_switch"}).data
        second = self.client.post("/api/v1/stre/exam/warning/", {"token": token, "kind": "fullscreen_exit"}).data
        self.assertEqual((first["counted"], second["counted"], second["warning_count"]), (True, False, 1))

    def test_offline_cash_flow_slip_then_admin_cash_payment_generates_everything(self):
        token = self.register(exam_mode="offline").data["access_token"]
        reg = StreRegistration.objects.get()
        self.assertEqual(reg.status, "payment_pending")
        self.assertEqual(reg.roll_no, "")
        # Before paying: the slip downloads, nothing else is generated.
        slip = self.client.post("/api/v1/stre/registration/download/", {"token": token})
        self.assertEqual(slip.status_code, 200)
        self.assertIn("Registration-Slip", slip["Content-Disposition"])
        self.assertEqual(self.client.post("/api/v1/stre/admit-card/download/", {"token": token}).status_code, 400)
        # The exam cell sees the unpaid offline candidate in the default list, takes cash and marks it.
        self.client.force_authenticate(self.stre_admin)
        listed = self.client.get(f"/api/v1/stre/admin/registrations/?exam={self.exam.pk}").data
        self.assertEqual(listed["count"], 1)
        bad = self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {"method": "gold"})
        self.assertEqual(bad.status_code, 400)
        paid = self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {"method": "cash", "reference": "Receipt 12", "issue_admit_card": True}, format="json")
        self.assertEqual(paid.status_code, 200, paid.data)
        reg.refresh_from_db()
        self.assertEqual((reg.status, reg.payment_method, reg.payment_reference), ("admit_card_issued", "cash", "Receipt 12"))
        self.assertTrue(reg.roll_no)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post("/api/v1/stre/admit-card/download/", {"token": token}).status_code, 200)
        self.assertIn("STRE-Registration-", self.client.post("/api/v1/stre/registration/download/", {"token": token})["Content-Disposition"])

    def test_fee_ledger_lists_who_paid_with_search_and_filters(self):
        self.register(exam_mode="offline")
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        url = "/api/v1/stre/admin/registrations/payments/"
        self.assertEqual(self.client.get(url).data["count"], 0)  # unpaid is not in the ledger
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {"method": "cash", "reference": "R-77"}, format="json")
        data = self.client.get(url).data
        self.assertEqual((data["count"], float(data["total_amount"])), (1, float(reg.amount)))
        row = data["results"][0]
        self.assertEqual((row["registration_no"], row["method_label"], row["reference"]), (reg.registration_no, "Cash", "R-77"))
        self.assertNotEqual(row["recorded_by"], "-")
        today = timezone.localdate().isoformat()
        for params, expected in ((f"?method=cash&from={today}&to={today}", 1), ("?method=online", 0), ("?method=upi", 0),
                                 (f"?q={reg.first_name[:3]}", 1), ("?q=nobody-matches", 0), ("?q=R-77", 1), ("?from=2000-01-01&to=2000-01-02", 0)):
            self.assertEqual(self.client.get(url + params).data["count"], expected, params)
        self.assertEqual(self.client.get(url + "?from=bad").status_code, 400)
        csv_body = b"".join(self.client.get(url + "?export=csv").streaming_content).decode("utf-8")
        self.assertIn("R-77", csv_body)
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(url).status_code, (401, 403))

    def test_unpaid_online_registration_is_listed_but_gets_nothing(self):
        self.register(exam_mode="online")
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.get(f"/api/v1/stre/admin/registrations/?exam={self.exam.pk}").data["count"], 1)
        # No fee, no admit card and no exam, whatever the mode.
        self.assertEqual(self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/issue-admit-card/").status_code, 400)
        reg.refresh_from_db()
        self.assertEqual(reg.status, "payment_pending")
        with self.assertRaises(ValidationError):
            exam_engine.ensure_eligible(reg)

    def test_admin_switches_offline_to_online_until_the_exam_starts(self):
        token = self._paid_online_token(checked=False)
        StreRegistration.objects.update(exam_mode="offline")
        reg = StreRegistration.objects.get()
        url = f"/api/v1/stre/admin/registrations/{reg.id}/change-mode/"
        self.assertEqual(self.client.post("/api/v1/stre/change-mode/", {"token": token, "exam_mode": "online"}).status_code, 404)  # candidates cannot
        self.assertIn(self.client.post(url, {"exam_mode": "online"}).status_code, (401, 403))
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.post(url, {"exam_mode": "space"}).status_code, 400)
        switched = self.client.post(url, {"exam_mode": "online"})
        self.assertEqual((switched.status_code, switched.data["exam_mode"]), (200, "online"))
        self.client.force_authenticate(None)
        self.client.post("/api/v1/stre/exam/system-check/", {"token": token})
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.client.force_authenticate(self.stre_admin)
        back = self.client.post(url, {"exam_mode": "offline"})
        self.assertEqual(back.status_code, 400)
        self.assertIn("already opened", str(back.data["detail"]))

    def test_cannot_switch_to_online_when_not_offered(self):
        self.register(exam_mode="offline")
        self.exam.online_window_start = None
        self.exam.online_window_end = None
        self.exam.save()
        self.client.force_authenticate(self.stre_admin)
        r = self.client.post(f"/api/v1/stre/admin/registrations/{StreRegistration.objects.get().id}/change-mode/", {"exam_mode": "online"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("not offered", str(r.data["detail"]))

    def test_full_online_exam_journey(self):
        """End to end, the way a candidate and the exam cell use it."""
        from . import exam_engine
        from .models import StreResult

        token = self._paid_online_token(checked=False)
        reg = StreRegistration.objects.get()
        # 1. Start is refused until the device check is done.
        self.assertEqual(self.client.post("/api/v1/stre/exam/start/", {"token": token}).status_code, 400)
        self.assertEqual(self.client.post("/api/v1/stre/exam/system-check/", {"token": token}).status_code, 200)
        state = self.client.post("/api/v1/stre/exam/start/", {"token": token}).data
        self.assertEqual(state["status"], "in_progress")
        self.assertEqual(len(state["questions"]), 2)
        self.assertNotIn("is_correct", str(state["questions"]))  # answers never leak to the candidate
        # 2. Answer, change an answer, answer again — the last choice wins.
        ans = lambda q, o: self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(q.id), "selected_option_id": str(o.id)})  # noqa: E731
        self.assertEqual(ans(self.q1, self.q1_correct).status_code, 200)
        self.assertEqual(ans(self.q2, self.q2_wrong).status_code, 200)
        self.assertEqual(ans(self.q2, self.q2_correct).status_code, 200)
        # 3. No early submit.
        self.assertEqual(self.client.post("/api/v1/stre/exam/submit/", {"token": token}).status_code, 400)
        # 4. Exam cell sees live progress and which questions were attempted.
        self.client.force_authenticate(self.stre_admin)
        row = self.client.get(f"/api/v1/stre/admin/online-monitor/?exam={self.exam.pk}").data["results"][0]
        self.assertEqual((row["exam_state"], row["answered"], row["total_questions"]), ("active", 2, 2))
        sheet = self.client.get(f"/api/v1/stre/admin/online-monitor/{reg.pk}/answers/").data
        self.assertEqual(sheet["answered"], 2)
        self.assertEqual({r["selected_text"] for r in sheet["questions"]}, {"4", "6"})
        readiness = self.client.get(f"/api/v1/stre/admin/online-monitor/?exam={self.exam.pk}").data["readiness"][0]
        self.assertEqual(readiness["stage"], "ready")
        self.client.force_authenticate(None)
        # 5. Feedback is not allowed while the exam is running.
        self.assertEqual(self.client.post("/api/v1/stre/exam/feedback/", {"token": token, "rating": 5, "design_rating": 5}).status_code, 400)
        # 6. Time runs out; the server sweep submits it even if the page is closed.
        StreExamSession.objects.update(ends_at=timezone.now() - datetime.timedelta(seconds=1))
        exam_engine.auto_submit_expired()
        session = StreExamSession.objects.get()
        self.assertEqual(session.status, "auto_submitted")
        self.assertEqual(session.score, Decimal("5"))
        self.assertEqual(StreResult.objects.get(registration=reg).marks, Decimal("5"))
        # 7. After submit: no more answers; feedback once.
        self.assertEqual(ans(self.q1, self.q1_wrong).status_code, 400)
        self.assertFalse(self.client.get(f"/api/v1/stre/exam/feedback/?token={token}").data["already_submitted"])
        self.assertEqual(self.client.post("/api/v1/stre/exam/feedback/", {"token": token, "rating": 4, "design_rating": 5, "comments": "Quick notes: Time was enough"}).status_code, 201)
        self.assertEqual(self.client.post("/api/v1/stre/exam/feedback/", {"token": token, "rating": 4, "design_rating": 5}).status_code, 400)
        # 8. Result: only candidate, all marks in -> can publish; merit because marks > 0.
        self.client.force_authenticate(self.stre_admin)
        pub = self.client.post("/api/v1/stre/admin/results/publish/", {"exam": str(self.exam.id), "publish": True}, format="json")
        self.assertEqual(pub.status_code, 200, pub.data)
        self.assertEqual(StreResult.objects.get(registration=reg).award, "First Topper Certificate")
        self.client.post("/api/v1/stre/admin/results/publish/", {"exam": str(self.exam.id), "publish": False}, format="json")
        # 9. Reset for a re-test: fresh attempt, old result and feedback gone, registration kept.
        self.assertEqual(self.client.post(f"/api/v1/stre/admin/online-monitor/{reg.pk}/reset/").status_code, 200)
        self.assertFalse(StreResult.objects.filter(registration=reg).exists())
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post("/api/v1/stre/exam/system-check/", {"token": token}).status_code, 200)
        again = self.client.post("/api/v1/stre/exam/start/", {"token": token}).data
        self.assertEqual(again["status"], "in_progress")
        self.assertTrue(all(q["selected_option_id"] is None for q in again["questions"]))

    def test_closed_exam_portal_blocks_system_check_and_start(self):
        token = self._paid_online_token(checked=False)
        self.exam.online_exam_open = False
        self.exam.save(update_fields=["online_exam_open"])
        for path in ("system-check/", "start/"):
            res = self.client.post("/api/v1/stre/exam/" + path, {"token": token})
            self.assertEqual(res.status_code, 400)
            self.assertIn("has not opened the online exam", str(res.data))
        self.exam.online_exam_open = True
        self.exam.save(update_fields=["online_exam_open"])
        self.assertEqual(self.client.post("/api/v1/stre/exam/system-check/", {"token": token}).status_code, 200)

    def test_system_check_required_and_expires(self):
        from .models import StreExamSession

        token = self._paid_online_token(checked=False)
        endpoint = "/api/v1/stre/exam/"
        self.assertEqual(self.client.post(endpoint + "start/", {"token": token}).status_code, 400)
        self.assertEqual(self.client.post(endpoint + "system-check/", {"token": "wrong"}).status_code, 404)
        check = self.client.post(endpoint + "system-check/", {"token": token})
        self.assertEqual(check.data["status"], "not_started")
        self.assertEqual(check.data["questions"], [])
        session = StreExamSession.objects.get()
        self.assertIsNotNone(session.system_check_passed_at)
        self.assertIsNone(session.started_at)
        self.assertEqual(self.client.post(endpoint + "submit/", {"token": token}).status_code, 400)
        session.system_check_passed_at = timezone.now() - datetime.timedelta(minutes=11)
        session.save()
        self.assertEqual(self.client.post(endpoint + "start/", {"token": token}).status_code, 400)
        self.client.post(endpoint + "system-check/", {"token": token})
        self.assertEqual(self.client.post(endpoint + "start/", {"token": token}).data["status"], "in_progress")

    def test_online_exam_start_marks_attendance_automatically(self):
        from .models import StreExamAttendance

        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        reg = StreRegistration.objects.get()
        mark = StreExamAttendance.objects.get(registration=reg)
        self.assertEqual((mark.status, mark.source), ("present", "online"))

    def test_online_exam_serves_only_the_candidate_class_band(self):
        self.q1.class_band = "3-5"
        self.q1.save(update_fields=["class_band"])
        self.q2.class_band = "6-8"
        self.q2.save(update_fields=["class_band"])
        token = self._paid_online_token()
        state = self.client.post("/api/v1/stre/exam/start/", {"token": token}).data
        self.assertEqual([q["id"] for q in state["questions"]], [str(self.q2.id)])

    def test_candidate_profile_shows_exam_pattern_before_start(self):
        self.q1.section = "Section A"
        self.q1.save(update_fields=["section"])
        self.q2.section = "Section B"
        self.q2.save(update_fields=["section"])
        self.exam.negative_marking = Decimal("0.50")
        self.exam.section_time_limits = {"Section A": 30, "Section B": 20}
        self.exam.save(update_fields=["negative_marking", "section_time_limits"])
        token = self._paid_online_token(checked=False)
        pattern = self.client.post("/api/v1/stre/exam/candidate/", {"token": token}).data["pattern"]
        self.assertEqual((pattern["question_count"], pattern["total_marks"], pattern["negative_marking"], pattern["duration_minutes"]), (2, "5", "0.50", 50))
        self.assertEqual([(s["label"], s["questions"], s["marks"], s["minutes"]) for s in pattern["sections"]],
                         [("Section A", 1, "2", 30), ("Section B", 1, "3", 20)])

    def test_section_timer_blocks_late_answers_and_early_finish_moves_timer(self):
        self.q1.section = "Section A"
        self.q1.save(update_fields=["section"])
        self.q2.section = "Section B"
        self.q2.save(update_fields=["section"])
        self.exam.online_duration_minutes = 60
        self.exam.section_time_limits = {"Section A": 30, "Section B": 30}
        self.exam.save(update_fields=["online_duration_minutes", "section_time_limits"])
        token = self._paid_online_token()
        start = self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.assertEqual(start.status_code, 200)
        self.assertEqual((start.data["active_section_label"], start.data["section_number"], start.data["section_count"]), ("Section A", 1, 2))
        self.assertGreater(start.data["section_remaining_seconds"], 1700)
        self.assertEqual(self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q2.id), "selected_option_id": str(self.q2_correct.id)}).status_code, 400)
        next_state = self.client.post("/api/v1/stre/exam/advance-section/", {"token": token})
        self.assertEqual((next_state.status_code, next_state.data["active_section_label"], next_state.data["section_number"]), (200, "Section B", 2))
        answer = self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q2.id), "selected_option_id": str(self.q2_correct.id)})
        self.assertEqual(answer.status_code, 200)

    def test_subject_questions_are_filtered_and_section_labels_are_returned(self):
        self.q1.subject = "Mathematics"
        self.q1.section = "Arithmetic"
        self.q1.save(update_fields=["subject", "section"])
        other = StreQuestion.objects.create(exam=self.exam, subject="Science", section="Biology", text="Science only?", order=3)
        StreQuestionOption.objects.create(question=other, text="Yes", is_correct=True, order=1)
        StreQuestionOption.objects.create(question=other, text="No", order=2)
        token = self._paid_online_token()
        start = self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.assertEqual(start.status_code, 200, start.data)
        self.assertEqual(len(start.data["questions"]), 2)
        question = next(item for item in start.data["questions"] if item["id"] == str(self.q1.id))
        self.assertEqual((question["subject"], question["section"]), ("Mathematics", "Arithmetic"))

    def test_online_monitor_tracks_entry_activity_and_candidate_issue(self):
        from .models import StreExamSession

        token = self._paid_online_token()
        ping = self.client.post("/api/v1/stre/exam/ping/", {"token": token})
        self.assertEqual(ping.status_code, 200)
        session = StreExamSession.objects.get()
        self.assertIsNotNone(session.last_seen_at)
        issue = self.client.post("/api/v1/stre/exam/report-issue/", {"token": token, "note": "Exam page is freezing"})
        self.assertEqual(issue.status_code, 200)
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        url = f"/api/v1/stre/admin/online-monitor/?exam={self.exam.pk}"
        report = self.client.get(url)
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.data["counts"]["system_check"], 1)
        self.assertEqual(report.data["counts"]["issues"], 1)
        self.assertEqual(report.data["results"][0]["issue_note"], "Exam page is freezing")
        resolved = self.client.post(f"/api/v1/stre/admin/online-monitor/{reg.pk}/resolve/")
        self.assertEqual(resolved.status_code, 200)
        self.assertEqual(self.client.get(url).data["counts"]["issues"], 0)
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(url).status_code, (401, 403))

    def test_attendance_sheet_includes_all_forms_and_admin_can_mark_offline(self):
        self.register(exam_mode="offline")
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        url = f"/api/v1/stre/admin/registrations/attendance/?exam={self.exam.pk}"
        sheet = self.client.get(url)
        self.assertEqual(sheet.status_code, 200)
        self.assertEqual(sheet.data["counts"]["total"], 1)
        self.assertEqual(sheet.data["counts"]["offline"], 1)
        self.assertEqual(sheet.data["counts"]["eligible"], 0)
        self.assertEqual(sheet.data["results"][0]["attendance"], "pending")
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.pk}/mark-paid/", {})
        marked = self.client.post(f"/api/v1/stre/admin/registrations/{reg.pk}/attendance/", {"status": "present"})
        self.assertEqual(marked.status_code, 200)
        sheet = self.client.get(url)
        self.assertEqual(sheet.data["counts"]["present"], 1)
        self.assertEqual(sheet.data["counts"]["eligible"], 1)
        self.assertEqual(sheet.data["results"][0]["attendance_source"], "admin")
        pdf = self.client.get(f"/api/v1/stre/admin/registrations/attendance/pdf/?exam={self.exam.pk}&mode=offline")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertIn("offline-attendance.pdf", pdf["Content-Disposition"])
        self.assertTrue(b"%PDF" in b"".join(pdf.streaming_content))
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(url).status_code, (401, 403))

    def test_stale_session_cannot_change_submitted_answer(self):
        from . import exam_engine
        from .models import StreExamSession

        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        stale = StreExamSession.objects.get()
        exam_engine.save_answer(stale, self.q1.id, self.q1_correct.id)
        exam_engine.grade_and_submit(stale)
        with self.assertRaises(ValidationError):
            exam_engine.save_answer(stale, self.q1.id, self.q1_wrong.id)
        self.assertEqual(exam_engine.grade_and_submit(stale).score, Decimal("2"))

    def test_proctor_upload_and_private_review(self):
        from PIL import Image
        from .models import StreExamSession, StreProctorSnapshot

        token = self._paid_online_token()
        reg = StreRegistration.objects.get()
        endpoint = "/api/v1/stre/exam/"
        gallery = f"/api/v1/stre/admin/registrations/{reg.pk}/snapshots/"
        buff = io.BytesIO()
        Image.new("RGB", (24, 18), "blue").save(buff, "JPEG")
        jpeg = buff.getvalue()

        def upload(key=token, data=jpeg, content_type="image/jpeg"):
            return self.client.post(endpoint + "snapshot/", {
                "token": key, "image": SimpleUploadedFile("capture.jpg", data, content_type=content_type),
            }, format="multipart")

        self.assertEqual(upload().status_code, 404)
        self.client.post(endpoint + "start/", {"token": token})
        self.assertEqual(upload("wrong").status_code, 404)
        self.assertEqual(upload(data=PNG).status_code, 400)
        self.assertEqual(upload(data=jpeg[:25]).status_code, 400)
        self.assertEqual(upload(content_type="text/plain").status_code, 400)
        self.assertEqual(upload(data=jpeg + bytes(1024 * 1024)).status_code, 400)
        self.assertEqual(upload().data, {"detail": "ok"})
        self.assertEqual(upload().status_code, 429)
        snap = StreProctorSnapshot.objects.get()
        self.assertIn("/proctor-snapshot/", snap.image.name)
        self.assertNotIn("snapshots", self.client.post(endpoint + "state/", {"token": token}).data)
        self.assertIn(self.client.get(gallery).status_code, (401, 403))
        self.assertIn(self.client.get(f"{gallery}{snap.pk}/").status_code, (401, 403))
        session = StreExamSession.objects.get()
        session.ends_at = timezone.now() - datetime.timedelta(seconds=1)
        session.save()
        self.assertEqual(upload().status_code, 404)
        self.client.post(endpoint + "submit/", {"token": token})
        self.assertEqual(upload().status_code, 404)
        self.client.force_authenticate(self.stre_admin)
        listing = self.client.get(gallery)
        self.assertEqual(len(listing.data), 1)
        response = self.client.get(listing.data[0]["url"])
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content), jpeg)
        self.assertEqual(self.client.get(f"{gallery}{reg.pk}/").status_code, 404)

    def test_exam_cannot_be_submitted_before_time_is_over(self):
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        early = self.client.post("/api/v1/stre/exam/submit/", {"token": token})
        self.assertEqual(early.status_code, 400)
        self.assertIn("automatically", str(early.data["detail"]))
        self.assertEqual(StreExamSession.objects.get().status, "in_progress")

    def test_zero_marks_never_gets_merit_even_at_top_rank(self):
        from .models import StreResult
        zero = StreResult(exam=self.exam, marks=Decimal("0"), rank=1)
        self.assertEqual(zero.award, "Certificate of Participation")
        self.assertEqual(StreResult(exam=self.exam, marks=Decimal("1"), rank=1).award, "First Topper Certificate")
        self.assertEqual(StreResult(exam=self.exam, marks=Decimal("5"), rank=2).award, "Second Topper Certificate")
        self.assertEqual(StreResult(exam=self.exam, marks=Decimal("5"), rank=3).award, "Third Topper Certificate")
        self.assertEqual(StreResult(exam=self.exam, marks=Decimal("5"), rank=4).award, "Certificate of Participation")

    def test_admin_can_reset_an_attempt_for_a_retest(self):
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        StreExamSession.objects.update(ends_at=timezone.now() - datetime.timedelta(seconds=1))
        self.assertEqual(self.client.post("/api/v1/stre/exam/submit/", {"token": token}).status_code, 200)
        reg = StreRegistration.objects.get()
        url = f"/api/v1/stre/admin/online-monitor/{reg.pk}/reset/"
        self.assertIn(self.client.post(url).status_code, (401, 403))
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.post(url).status_code, 200)
        self.assertFalse(StreExamSession.objects.exists())
        self.assertTrue(StreRegistration.objects.filter(pk=reg.pk).exists())
        self.assertEqual(self.client.post(url).status_code, 400)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post("/api/v1/stre/exam/system-check/", {"token": token}).status_code, 200)
        self.assertEqual(self.client.post("/api/v1/stre/exam/start/", {"token": token}).status_code, 200)

    def test_notice_placeholders_follow_exam_settings(self):
        from .models import StreNotice
        StreNotice.objects.create(title="Exam on {exam_date}", body="Apply by {last_date}. Time {exam_time}.")
        self.exam.online_window_start = datetime.time(10, 0)
        self.exam.online_window_end = datetime.time(12, 30)
        self.exam.save()
        self.exam.refresh_from_db()
        self.assertEqual(self.exam.exam_time, "10:00 AM – 12:30 PM")
        row = self.client.get("/api/v1/stre/notices/").data[0]
        self.assertNotIn("{", row["title"] + row["body"])
        self.assertIn(f"{self.exam.exam_date.day} {self.exam.exam_date:%B %Y}", row["title"])
        self.assertIn("10:00 AM – 12:30 PM", row["body"])

    def test_admin_sees_which_questions_were_attempted(self):
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q1.id), "selected_option_id": str(self.q1_correct.id)})
        reg = StreRegistration.objects.get()
        url = f"/api/v1/stre/admin/online-monitor/{reg.pk}/answers/"
        self.assertIn(self.client.get(url).status_code, (401, 403))
        self.client.force_authenticate(self.stre_admin)
        sheet = self.client.get(url)
        self.assertEqual(sheet.status_code, 200)
        self.assertEqual(sheet.data["answered"], 1)
        self.assertEqual(sheet.data["total"], len(sheet.data["questions"]))
        q1_row = next(r for r in sheet.data["questions"] if r["id"] == str(self.q1.id))
        self.assertTrue(q1_row["answered"])
        self.assertEqual(q1_row["selected_text"], self.q1_correct.text)
        self.assertIn(q1_row["selected_letter"], "ABCD")
        self.assertFalse(next(r for r in sheet.data["questions"] if r["id"] == str(self.q2.id))["answered"])

    def test_no_negative_marking_wrong_answer_scores_zero(self):
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q1.id), "selected_option_id": str(self.q1_correct.id)})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q2.id), "selected_option_id": str(self.q2_wrong.id)})
        StreExamSession.objects.update(ends_at=timezone.now() - datetime.timedelta(seconds=1))  # exam time over
        result = self.client.post("/api/v1/stre/exam/submit/", {"token": token}).data
        self.assertEqual(result["score"], "2.00")  # q1 correct (+2), q2 wrong (0, no negative marking set)

    def test_negative_marking_deducts_for_wrong_answer(self):
        self.exam.negative_marking = Decimal("0.5")
        self.exam.save()
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q1.id), "selected_option_id": str(self.q1_correct.id)})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q2.id), "selected_option_id": str(self.q2_wrong.id)})
        StreExamSession.objects.update(ends_at=timezone.now() - datetime.timedelta(seconds=1))  # exam time over
        result = self.client.post("/api/v1/stre/exam/submit/", {"token": token}).data
        self.assertEqual(result["score"], "1.50")  # q1 correct (+2), q2 wrong (-0.5)
        self.assertEqual((result["correct_answers"], result["wrong_answers"], result["unanswered_answers"], result["accuracy"]), (1, 1, 0, 50.0))

    def test_unanswered_question_gets_no_penalty(self):
        self.exam.negative_marking = Decimal("0.5")
        self.exam.save()
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q1.id), "selected_option_id": str(self.q1_correct.id)})
        # q2 left unanswered
        StreExamSession.objects.update(ends_at=timezone.now() - datetime.timedelta(seconds=1))  # exam time over
        result = self.client.post("/api/v1/stre/exam/submit/", {"token": token}).data
        self.assertEqual(result["score"], "2.00")  # only q1's +2, no penalty for leaving q2 blank

    def test_negative_marking_floors_total_at_zero(self):
        self.exam.negative_marking = Decimal("5")
        self.exam.save()
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q1.id), "selected_option_id": str(self.q1_wrong.id)})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q2.id), "selected_option_id": str(self.q2_wrong.id)})
        StreExamSession.objects.update(ends_at=timezone.now() - datetime.timedelta(seconds=1))  # exam time over
        result = self.client.post("/api/v1/stre/exam/submit/", {"token": token}).data
        self.assertEqual(result["score"], "0.00")  # -10 raw, floored at 0

    def test_submit_syncs_score_into_stre_result(self):
        self.exam.negative_marking = Decimal("0.5")
        self.exam.save()
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q1.id), "selected_option_id": str(self.q1_correct.id)})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q2.id), "selected_option_id": str(self.q2_wrong.id)})
        StreExamSession.objects.update(ends_at=timezone.now() - datetime.timedelta(seconds=1))  # exam time over
        self.client.post("/api/v1/stre/exam/submit/", {"token": token})
        from .models import StreResult
        result = StreResult.objects.get()
        self.assertEqual(result.marks, Decimal("1.50"))
        self.assertEqual((result.correct_answers, result.wrong_answers, result.unanswered_answers, result.accuracy), (1, 1, 0, Decimal("50.00")))
        self.assertFalse(result.is_absent)

    def test_exam_state_exposes_negative_marking_rule(self):
        self.exam.negative_marking = Decimal("0.25")
        self.exam.save()
        token = self._paid_online_token()
        state = self.client.post("/api/v1/stre/exam/start/", {"token": token}).data
        self.assertEqual(state["negative_marking"], "0.25")

    def test_submit_sends_no_feedback_email(self):
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        mail.outbox.clear()
        StreExamSession.objects.update(ends_at=timezone.now() - datetime.timedelta(seconds=1))  # exam time over
        self.client.post("/api/v1/stre/exam/submit/", {"token": token})
        self.assertEqual(len(mail.outbox), 0)  # feedback form is on screen, no email

    def test_auto_submit_sweep_grades_once_without_feedback_email(self):
        from django.core.management import call_command
        from .models import StreResult, StreExamSession
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q1.id), "selected_option_id": str(self.q1_correct.id)})
        reg = StreRegistration.objects.get()
        call_command("stre_auto_submit_expired", stdout=io.StringIO())
        self.assertFalse(StreResult.objects.filter(registration=reg).exists())
        reg.exam_session.ends_at = timezone.now() - datetime.timedelta(minutes=1)
        reg.exam_session.save(update_fields=["ends_at"])
        mail.outbox.clear()
        call_command("stre_auto_submit_expired", stdout=io.StringIO())
        call_command("stre_auto_submit_expired", stdout=io.StringIO())
        self.assertEqual(StreExamSession.objects.get(registration=reg).status, "auto_submitted")
        self.assertEqual(StreResult.objects.get(registration=reg).marks, Decimal("2"))
        self.assertEqual(len(mail.outbox), 0)

    def test_once_submitted_exam_cannot_be_retaken(self):
        """Ek baar exam submit ho jaye to dobara start/answer/submit kuch bhi score/answers badal na sake."""
        token = self._paid_online_token()
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q1.id), "selected_option_id": str(self.q1_correct.id)})
        StreExamSession.objects.update(ends_at=timezone.now() - datetime.timedelta(seconds=1))  # exam time over
        first_submit = self.client.post("/api/v1/stre/exam/submit/", {"token": token}).data
        self.assertEqual(first_submit["status"], "submitted")
        self.assertEqual(first_submit["score"], "2.00")

        # Calling start/submit again must not reset the session or change the score.
        restart = self.client.post("/api/v1/stre/exam/start/", {"token": token}).data
        self.assertEqual(restart["status"], "submitted")
        self.assertEqual(restart["score"], "2.00")

        StreExamSession.objects.update(ends_at=timezone.now() - datetime.timedelta(seconds=1))  # exam time over
        resubmit = self.client.post("/api/v1/stre/exam/submit/", {"token": token}).data
        self.assertEqual(resubmit["status"], "submitted")
        self.assertEqual(resubmit["score"], "2.00")

        # Trying to change an answer after submission is rejected outright.
        tamper = self.client.post("/api/v1/stre/exam/answer/", {"token": token, "question_id": str(self.q2.id), "selected_option_id": str(self.q2_correct.id)})
        self.assertEqual(tamper.status_code, 400)

        self.assertEqual(StreExamSession.objects.count(), 1)  # no second attempt/session was ever created


class StreFeedbackTests(StreBase):
    def setUp(self):
        super().setUp()
        today = timezone.localdate()
        self.exam.exam_date = today
        self.exam.online_window_start = datetime.time(0, 0)
        self.exam.online_window_end = datetime.time(23, 59)
        self.exam.online_exam_open = True
        self.exam.save()
        self.q = StreQuestion.objects.create(exam=self.exam, text="2 + 2 = ?", order=1)
        StreQuestionOption.objects.create(question=self.q, text="4", is_correct=True, order=1)
        StreQuestionOption.objects.create(question=self.q, text="5", order=2)

    def _submitted_token(self):
        token = self.register(exam_mode="online").data["access_token"]
        reg = StreRegistration.objects.get()
        self.client.force_authenticate(self.stre_admin)
        self.client.post(f"/api/v1/stre/admin/registrations/{reg.id}/mark-paid/", {})
        self.client.force_authenticate(None)
        self.client.post("/api/v1/stre/exam/system-check/", {"token": token})
        self.client.post("/api/v1/stre/exam/start/", {"token": token})
        StreExamSession.objects.update(ends_at=timezone.now() - datetime.timedelta(seconds=1))  # exam time over
        self.client.post("/api/v1/stre/exam/submit/", {"token": token})
        return token

    def test_feedback_rejected_before_exam_submitted(self):
        token = self.register(exam_mode="online").data["access_token"]
        response = self.client.post("/api/v1/stre/exam/feedback/", {"token": token, "rating": 5, "design_rating": 4, "comments": "Good"})
        self.assertEqual(response.status_code, 400)

    def test_feedback_accepted_after_submit(self):
        token = self._submitted_token()
        response = self.client.post("/api/v1/stre/exam/feedback/", {"token": token, "rating": 5, "design_rating": 4, "comments": "Smooth experience"})
        self.assertEqual(response.status_code, 201)
        from .models import StreFeedback
        feedback = StreFeedback.objects.get()
        self.assertEqual((feedback.rating, feedback.design_rating, feedback.comments), (5, 4, "Smooth experience"))

    def test_feedback_cannot_be_submitted_twice(self):
        token = self._submitted_token()
        self.client.post("/api/v1/stre/exam/feedback/", {"token": token, "rating": 5, "design_rating": 4})
        second = self.client.post("/api/v1/stre/exam/feedback/", {"token": token, "rating": 1, "design_rating": 1})
        self.assertEqual(second.status_code, 400)
        from .models import StreFeedback
        self.assertEqual(StreFeedback.objects.count(), 1)

    def test_feedback_rating_must_be_one_to_five(self):
        token = self._submitted_token()
        response = self.client.post("/api/v1/stre/exam/feedback/", {"token": token, "rating": 6, "design_rating": 4})
        self.assertEqual(response.status_code, 400)

    def test_already_submitted_flag_via_get(self):
        token = self._submitted_token()
        before = self.client.get(f"/api/v1/stre/exam/feedback/?token={token}").data
        self.assertFalse(before["already_submitted"])
        self.client.post("/api/v1/stre/exam/feedback/", {"token": token, "rating": 5, "design_rating": 5})
        after = self.client.get(f"/api/v1/stre/exam/feedback/?token={token}").data
        self.assertTrue(after["already_submitted"])

    def test_admin_can_list_feedback_but_not_candidates(self):
        token = self._submitted_token()
        self.client.post("/api/v1/stre/exam/feedback/", {"token": token, "rating": 5, "design_rating": 4, "comments": "Great"})

        anon = self.client.get("/api/v1/stre/admin/feedback/")
        self.assertEqual(anon.status_code, 401)

        self.client.force_authenticate(self.stre_admin)
        rows = self.client.get("/api/v1/stre/admin/feedback/").data["results"]
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["rating"], rows[0]["design_rating"], rows[0]["comments"]), (5, 4, "Great"))
        self.assertEqual(rows[0]["registration_no"], StreRegistration.objects.get().registration_no)

        # Admin cannot create or edit feedback, only delete it.
        self.assertEqual(self.client.post("/api/v1/stre/admin/feedback/", {"rating": 1, "design_rating": 1}).status_code, 405)
        self.assertEqual(self.client.patch(f"/api/v1/stre/admin/feedback/{rows[0]['id']}/", {"rating": 1}).status_code, 405)
        self.assertEqual(self.client.delete(f"/api/v1/stre/admin/feedback/{rows[0]['id']}/").status_code, 204)
        self.assertEqual(StreFeedback.objects.count(), 0)

    def test_admin_can_clear_all_exam_data_then_delete_exam(self):
        self._submitted_token()
        exam = StreRegistration.objects.get().exam
        url = f"/api/v1/stre/admin/exams/{exam.pk}/clear-data/"
        self.client.force_authenticate(self.stre_admin)
        self.assertEqual(self.client.delete(f"/api/v1/stre/admin/exams/{exam.pk}/").status_code, 400)
        self.assertEqual(self.client.post(url, {"confirm": "WRONG"}).status_code, 400)
        self.assertTrue(StreRegistration.objects.filter(exam=exam).exists())
        res = self.client.post(url, {"confirm": exam.code.lower()})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["registrations"], 1)
        self.assertFalse(StreRegistration.objects.filter(exam=exam).exists())
        self.assertEqual(self.client.delete(f"/api/v1/stre/admin/exams/{exam.pk}/").status_code, 204)


class StreCandidateLoginTests(StreBase):
    def _candidate(self, login_enabled=True, dob="2010-08-15"):
        self.register(date_of_birth=dob)
        reg = StreRegistration.objects.get()
        reg.date_of_birth = datetime.date.fromisoformat(dob)
        reg.login_enabled = login_enabled
        reg.save(update_fields=["date_of_birth", "login_enabled"])
        return reg

    def _login(self, registration_no, password):
        return self.client.post("/api/v1/stre/candidate/login/", {"registration_no": registration_no, "password": password, **self.captcha()})

    @mock.patch("apps.stre.candidate_auth.emails.send_otp")
    def test_recovery_otp_is_only_sent_for_email_in_stre_database(self, send_otp):
        response = self.client.post("/api/v1/stre/candidate/recovery-otp/", {"email": "unknown@example.com"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["otp_sent"])
        self.assertEqual(response.data["detail"], "No account is associated with this email in the STRE exam portal.")
        self.assertFalse(send_otp.called)
        self.assertFalse(security.StreEmailOtp.objects.exists())

        self.register()
        response = self.client.post("/api/v1/stre/candidate/recovery-otp/", {"email": "RIYA@example.com"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["otp_sent"])
        self.assertEqual(response.data["detail"], "A recovery code has been sent to the registered email inbox.")
        send_otp.assert_called_once()
        self.assertTrue(security.StreEmailOtp.objects.filter(email="riya@example.com").exists())

    @mock.patch("apps.stre.emails._send", return_value=(True, None))
    def test_forgot_registration_number_email_renders_after_valid_otp(self, send):
        result = emails.send_registration_numbers("riya@example.com", ["STRE26-000123"])
        self.assertTrue(result)
        html = send.call_args.args[3]
        self.assertIn("You asked to recover your STRE registration number", html)
        self.assertIn("STRE26-000123", html)

    def test_login_succeeds_with_correct_registration_no_and_dob(self):
        reg = self._candidate()
        response = self._login(reg.registration_no, "15082010")
        self.assertEqual(response.status_code, 200)
        self.assertIn("stre_candidate", response.cookies)

        me = self.client.get("/api/v1/stre/candidate/me/").data
        self.assertEqual((me["registration_no"], me["full_name"]), (reg.registration_no, reg.full_name))

    def test_dob_remains_password_even_if_legacy_hash_exists(self):
        from django.contrib.auth.hashers import make_password

        reg = self._candidate()
        reg.password_hash = make_password("previous-reset-password")
        reg.save(update_fields=["password_hash"])
        response = self._login(reg.registration_no, "15082010")
        self.assertEqual(response.status_code, 200)

    def test_password_reset_api_is_removed(self):
        response = self.client.post("/api/v1/stre/candidate/password-reset/confirm/", {"reset_token": "x", "new_password": "somethingnew"})
        self.assertEqual(response.status_code, 404)

    def test_login_rejected_with_wrong_password(self):
        reg = self._candidate()
        response = self._login(reg.registration_no, "01011999")
        self.assertEqual(response.status_code, 401)
        self.assertNotIn("stre_candidate", response.cookies)

    def test_login_rejected_when_login_disabled(self):
        reg = self._candidate(login_enabled=False)
        response = self._login(reg.registration_no, "15082010")
        self.assertEqual(response.status_code, 403)

    def test_login_rejected_for_unknown_registration_no(self):
        response = self._login("STRE26999999", "15082010")
        self.assertEqual(response.status_code, 401)

    def test_me_rejected_without_login(self):
        response = self.client.get("/api/v1/stre/candidate/me/")
        self.assertEqual(response.status_code, 401)

    def test_logout_clears_session(self):
        reg = self._candidate()
        self._login(reg.registration_no, "15082010")
        self.assertEqual(self.client.get("/api/v1/stre/candidate/me/").status_code, 200)
        self.client.post("/api/v1/stre/candidate/logout/")
        self.assertEqual(self.client.get("/api/v1/stre/candidate/me/").status_code, 401)

    def test_admin_cannot_enable_login_without_date_of_birth(self):
        self.register(date_of_birth="2010-08-15")
        reg = StreRegistration.objects.get()
        reg.date_of_birth = None
        reg.save(update_fields=["date_of_birth"])
        self.client.force_authenticate(self.stre_admin)
        response = self.client.patch(f"/api/v1/stre/admin/registrations/{reg.id}/", {"login_enabled": True}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_disabling_login_immediately_revokes_an_existing_session(self):
        reg = self._candidate()
        self._login(reg.registration_no, "15082010")
        self.assertEqual(self.client.get("/api/v1/stre/candidate/me/").status_code, 200)
        reg.login_enabled = False
        reg.save(update_fields=["login_enabled"])
        self.assertEqual(self.client.get("/api/v1/stre/candidate/me/").status_code, 401)


class StreQuestionImportTests(StreBase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.stre_admin)

    def _xlsx(self, rows):
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.append(["Question", "Option A", "Option B", "Option C", "Option D", "Correct Option", "Marks"])
        for row in rows:
            ws.append(row)
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return SimpleUploadedFile("questions.xlsx", buf.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    def test_import_template_downloads_xlsx(self):
        response = self.client.get(f"/api/v1/stre/admin/questions/import-template/?exam={self.exam.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        self.assertIn("attachment;", response["Content-Disposition"])
        from openpyxl import load_workbook
        workbook = load_workbook(io.BytesIO(response.content), read_only=True, data_only=True)
        headers = [str(cell or "") for cell in next(workbook.active.iter_rows(values_only=True))]
        self.assertIn("Subject", headers)
        self.assertIn("Section", headers)
        sections = [row[2] for row in list(workbook.active.iter_rows(values_only=True))[1:5]]
        self.assertEqual(sections, ["Section A — Mathematics", "Section B — Science", "Section C — English", "Section D — General Knowledge & Reasoning"])

    def test_manual_question_create_accepts_frontend_exam_id(self):
        response = self.client.post("/api/v1/stre/admin/questions/", {
            "exam_id": str(self.exam.id), "subject": "Mathematics", "section": "Algebra",
            "text": "2 + 2?", "marks": "1", "order": 1, "is_active": True,
            "options": [
                {"text": "3", "is_correct": False, "order": 1},
                {"text": "4", "is_correct": True, "order": 2},
            ],
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        question = StreQuestion.objects.get()
        self.assertEqual((question.subject, question.section), ("Mathematics", "Algebra"))

    def test_bulk_import_preserves_subject_and_section(self):
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.append(["Subject", "Class Band", "Section", "Question", "Option A", "Option B", "Option C", "Option D", "Correct Option", "Marks"])
        ws.append(["Mathematics", "6-8", "Algebra", "2 + 2?", "3", "4", "5", "6", "B", 1])
        buf = io.BytesIO(); wb.save(buf); buf.seek(0)
        file = SimpleUploadedFile("questions.xlsx", buf.read())
        preview = self.client.post("/api/v1/stre/admin/questions/import/", {"exam": str(self.exam.id), "file": file, "dry_run": "true"}, format="multipart")
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.data["preview"][0]["subject"], "Mathematics")
        self.assertEqual(preview.data["preview"][0]["class_band"], "6-8")
        file.seek(0)
        file = SimpleUploadedFile("questions.xlsx", buf.getvalue())
        response = self.client.post("/api/v1/stre/admin/questions/import/", {"exam": str(self.exam.id), "file": file, "dry_run": "false"}, format="multipart")
        self.assertEqual(response.data["imported"], 1)
        question = StreQuestion.objects.get(text="2 + 2?")
        self.assertEqual((question.subject, question.class_band, question.section), ("Mathematics", "6-8", "Algebra"))

    def test_dry_run_reports_errors_without_saving(self):
        file = self._xlsx([
            ["What is the capital of India?", "Mumbai", "New Delhi", "Kolkata", "Chennai", "B", 1],
            ["Broken row", "Only A", "", "", "", "A", 1],  # missing options B-D
        ])
        response = self.client.post("/api/v1/stre/admin/questions/import/", {"exam": str(self.exam.id), "file": file, "dry_run": "true"}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total"], 2)
        self.assertEqual(response.data["invalid"], 1)
        self.assertTrue(response.data["errors"])
        self.assertEqual(StreQuestion.objects.count(), 0)  # dry run never saves

    def test_commit_imports_questions_and_options(self):
        file = self._xlsx([
            ["What is the capital of India?", "Mumbai", "New Delhi", "Kolkata", "Chennai", "B", 1],
            ["2 + 2 = ?", "3", "4", "5", "6", "B", 2],
        ])
        response = self.client.post("/api/v1/stre/admin/questions/import/", {"exam": str(self.exam.id), "file": file, "dry_run": "false"}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["imported"], 2)
        self.assertEqual(StreQuestion.objects.count(), 2)
        self.assertEqual(StreQuestionOption.objects.count(), 8)
        q2 = StreQuestion.objects.get(text="2 + 2 = ?")
        self.assertEqual(q2.marks, Decimal("2"))
        self.assertTrue(q2.options.get(text="4").is_correct)
        self.assertFalse(q2.options.get(text="3").is_correct)

    def test_commit_blocked_when_any_row_invalid(self):
        file = self._xlsx([
            ["Good question", "A", "B", "C", "D", "A", 1],
            ["Bad row", "A", "B", "C", "D", "Z", 1],  # invalid correct option
        ])
        response = self.client.post("/api/v1/stre/admin/questions/import/", {"exam": str(self.exam.id), "file": file, "dry_run": "false"}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["errors"])
        self.assertEqual(StreQuestion.objects.count(), 0)  # all-or-nothing: nothing saved

    def test_upload_into_chosen_section_and_class_band(self):
        file = self._xlsx([["Section pick question", "A", "B", "C", "D", "A", 2]])
        response = self.client.post("/api/v1/stre/admin/questions/import/", {
            "exam": str(self.exam.id), "file": file, "dry_run": "false",
            "section": "Section B — Science", "class_band": "6-8",
        }, format="multipart")
        self.assertEqual(response.status_code, 200)
        q = StreQuestion.objects.get(text="Section pick question")
        self.assertEqual((q.section, q.class_band), ("Section B — Science", "6-8"))


class StreResultTests(StreBase):
    def setUp(self):
        super().setUp()
        self.exam.fee = 0  # free exam: registration par hi roll no; admit card manual
        self.exam.save()
        people = [("Riya", "riya@example.com", "9876543210"), ("Aman", "aman@example.com", "9876543211"),
                  ("Neha", "neha@example.com", "9876543212"), ("Kabir", "kabir@example.com", "9876543213")]
        for first, email, mobile in people:
            res = self.register(first_name=first, email=email, mobile=mobile)
            self.assertEqual(res.data["status"], "paid", res.data)
        self.client.force_authenticate(self.stre_admin)
        gen = self.client.post("/api/v1/stre/admin/registrations/generate-admit-cards/", {"exam": str(self.exam.id), "send": "false"})
        self.assertEqual(gen.data["issued"], 4, gen.data)  # results sirf admit-card-issued candidates ke liye bante hain
        self.regs = list(StreRegistration.objects.order_by("roll_no"))

    def test_marks_rank_publish_result_and_certificate(self):
        r = [x.roll_no for x in self.regs]
        bad = self.client.post("/api/v1/stre/admin/results/save/", {"exam": str(self.exam.id), "rows": [{"roll_no": r[0], "marks": "150"}, {"roll_no": "99999999", "marks": "10"}]}, format="json")
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(len(bad.data["errors"]), 2)
        partial = self.client.post("/api/v1/stre/admin/results/save/", {"exam": str(self.exam.id), "rows": [{"roll_no": r[0], "marks": "90"}]}, format="json")
        self.assertEqual(partial.status_code, 200, partial.data)
        early = self.client.post("/api/v1/stre/admin/results/publish/", {"exam": str(self.exam.id), "publish": True}, format="json")
        self.assertEqual(early.status_code, 400)
        self.assertIn("missing for 3 of 4", str(early.data["detail"]))
        rows = [{"roll_no": r[0], "marks": "90"}, {"roll_no": r[1], "marks": "95.5"}, {"roll_no": r[2], "marks": "90"}, {"roll_no": r[3], "marks": "AB"}]
        ok = self.client.post("/api/v1/stre/admin/results/save/", {"exam": str(self.exam.id), "rows": rows}, format="json")
        self.assertEqual(ok.status_code, 200, ok.data)
        listing = {x["roll_no"]: x for x in self.client.get(f"/api/v1/stre/admin/results/?exam={self.exam.id}").data["rows"]}
        self.assertEqual([listing[x]["rank"] for x in r], [2, 1, 2, None])  # tie -> same rank
        self.assertTrue(listing[r[3]]["is_absent"])
        # percentile: 3 scored (95.5, 90, 90 tied). r1=95.5 -> (2 below + 1 equal/2)/3*100; tied r0/r2 -> (0 + 2/2)/3*100
        self.assertEqual(listing[r[1]]["percentile"], 83.33)
        self.assertEqual(listing[r[0]]["percentile"], 33.33)
        self.assertEqual(listing[r[2]]["percentile"], 33.33)
        self.assertIsNone(listing[r[3]]["percentile"])
        # publish se pehle candidate ko result nahi
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post("/api/v1/stre/result/", {"token": self.regs[1].access_token}).status_code, 400)
        self.assertFalse(self.client.get("/api/v1/stre/public/").data["results_published"])  # OFF: website par Result nahi
        self.assertIsNone(self.client.get("/api/v1/public-notices/").data["stre_result"])
        self.client.force_authenticate(self.stre_admin)
        mail.outbox.clear()
        pub = self.client.post("/api/v1/stre/admin/results/publish/", {"exam": str(self.exam.id), "publish": True, "email": True}, format="json")
        self.assertEqual(pub.status_code, 200, pub.data)
        self.assertEqual(pub.data["emails"], 4)
        self.assertEqual(sum("result" in m.subject.lower() for m in mail.outbox), 4)
        self.client.force_authenticate(None)
        top = self.client.post("/api/v1/stre/result/", {"roll_no": r[1], "date_of_birth": self.regs[1].date_of_birth.isoformat(), **self.captcha()}).data
        self.assertEqual((top["rank"], top["marks"], top["award"], top["percentage"], top["percentile"]), (1, 95.5, "First Topper Certificate", 95.5, 83.33))
        self.assertEqual(self.client.post("/api/v1/stre/result/", {"roll_no": r[1], "date_of_birth": "1990-01-01", **self.captcha()}).status_code, 400)
        verify = self.client.get(f"/api/v1/stre/certificate/verify/{top['certificate_code']}/")
        self.assertEqual((verify.data["valid"], verify.data["full_name"]), (True, self.regs[1].full_name))
        self.assertNotIn("mobile", verify.data)
        absent = self.client.post("/api/v1/stre/result/", {"token": self.regs[3].access_token}).data
        self.assertEqual((absent["is_absent"], absent["award"], absent["certificate_code"]), (True, "", ""))
        self.assertTrue(self.client.post("/api/v1/stre/status/", {"token": self.regs[1].access_token}).data["results_published"])
        self.assertTrue(self.client.get("/api/v1/stre/public/").data["results_published"])
        self.assertEqual(self.client.get("/api/v1/public-notices/").data["stre_result"], self.exam.title)
        # exam form se ON/OFF nahi hota (sirf Results page se)
        self.client.force_authenticate(self.stre_admin)
        self.client.patch(f"/api/v1/stre/admin/exams/{self.exam.id}/", {"results_published": False}, format="json")
        self.exam.refresh_from_db()
        self.assertTrue(self.exam.results_published)
        off = self.client.post("/api/v1/stre/admin/results/publish/", {"exam": str(self.exam.id), "publish": False}, format="json")
        self.assertEqual(off.status_code, 200)
        self.client.force_authenticate(None)
        self.assertFalse(self.client.get("/api/v1/stre/public/").data["results_published"])
        self.assertEqual(self.client.post("/api/v1/stre/result/", {"token": self.regs[1].access_token}).status_code, 400)

    def test_excel_upload_template_and_merit_export(self):
        from openpyxl import load_workbook
        tpl = self.client.get(f"/api/v1/stre/admin/results/template/?exam={self.exam.id}")
        wb = load_workbook(io.BytesIO(tpl.content))
        ws = wb.active
        self.assertEqual(ws.max_row, 5)  # header + 4 candidates
        for i, marks in zip(range(2, 6), (70, 88, None, 55)):
            ws.cell(row=i, column=5, value=marks)
        ws.cell(row=4, column=6, value="AB")
        buf = io.BytesIO(); wb.save(buf)
        up = self.client.post("/api/v1/stre/admin/results/upload/", {"exam": str(self.exam.id), "file": SimpleUploadedFile("m.xlsx", buf.getvalue())}, format="multipart")
        self.assertEqual(up.status_code, 200, up.data)
        self.assertEqual(up.data["saved"], 4)
        csv_text = self.client.get(f"/api/v1/stre/admin/results/export/?exam={self.exam.id}").content.decode("utf-8-sig")
        first = csv_text.splitlines()[1].split(",")
        self.assertEqual((first[0], first[1]), ("1", self.regs[1].roll_no))
        self.assertIn("AB", csv_text)
        school = make_school("r")
        self.client.force_authenticate(school["admin"])
        self.assertEqual(self.client.get(f"/api/v1/stre/admin/results/?exam={self.exam.id}").status_code, 403)
