import csv
import datetime
import logging
import re
from io import BytesIO

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, ProtectedError, Q, Sum
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import parsers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import OptionalCookieJWTAuthentication

from apps.core import phonepe
from apps.core.audit import get_client_ip, log_action
from apps.core.roles import Role
from apps.core.throttles import SharedNetworkThrottle, AtomicScopedRateThrottle

from . import emails, payments, question_import, security
from .pdf import (
    create_admit_card_pdf,
    create_attendance_sheet_pdf,
    create_payment_receipt_pdf,
    create_question_paper_pdf,
    create_registration_pdf,
)
from .models import (
    StreEmailLog,
    StreExam,
    StreExamAnswer,
    StreExamSession,
    StreExamAttendance,
    StreProctorSnapshot,
    StreExamSlot,
    StreFeedback,
    StreNotice,
    StreQuestion,
    StreQuestionOption,
    StreRegistration,
    StreResult,
    StreSubject,
    StreSupportTicket,
    class_level_label,
)
from .serializers import (
    StreSnapshotUploadSerializer,
    INTEREST_OPTIONS,
    StreEmailLogSerializer,
    StreExamCandidateSerializer,
    StreExamStateSerializer,
    StreFeedbackAdminSerializer,
    StreFeedbackSerializer,
    StreNoticeSerializer,
    StreQuestionSerializer,
    StreSupportCreateSerializer,
    StreSupportTicketSerializer,
    StreAdminRegistrationSerializer,
    StreAdminRegistrationUpdateSerializer,
    StreExamSerializer,
    StreExamSlotSerializer,
    StrePublicRegistrationSerializer,
    StreRegistrationCreateSerializer,
    StreSubjectSerializer,
)
from . import exam_engine
from .placeholders import exam_values, fill

CONTENT_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif", "webp": "image/webp"}

log = logging.getLogger(__name__)


class IsStreAdmin(BasePermission):
    """Sirf STRE portal admin (aur platform Super Admin). School ke admin/teacher ko access nahi."""

    message = "Only the exam portal administrator can do this."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role in (Role.STRE_ADMIN, Role.SUPER_ADMIN))


class StreThrottle(AtomicScopedRateThrottle):
    scope = "stre"


class CashfreeWebhookThrottle(AtomicScopedRateThrottle):
    """Trusted server-to-server callback from Cashfree, not public traffic — its own
    generous budget so a flood of garbage requests can't also eat into candidate-facing limits."""
    scope = "stre_webhook"


class StreOtpSendThrottle(SharedNetworkThrottle):
    """Own (tight) budget, separate from the general `stre` scope — an OTP-send endpoint
    is a classic email-bombing target and must not share headroom with ordinary browsing."""
    scope = "stre_otp_send"
    network_rate = "60/hour"


class StreOtpVerifyThrottle(SharedNetworkThrottle):
    """Own (tight) budget — guards against brute-forcing the 6-digit OTP code by request
    volume, on top of security.verify_otp()'s own per-code OTP_MAX_ATTEMPTS limit."""
    scope = "stre_otp_verify"


def _safe_form_url():
    """Sirf HTTPS payment link (jaise payments.cashfree.com) public ko bhejo."""
    url = (getattr(settings, "STRE_PAYMENT_FORM_URL", "") or "").strip()
    return url if url.startswith("https://") else ""


def current_exam():
    """Abhi registration le raha exam (sabse paas wala)."""
    today = timezone.localdate()
    return (
        StreExam.objects.filter(registration_open=True, last_date__gte=today).order_by("exam_date", "created_at").first()
    )


def _by_token(token):
    reg = StreRegistration.objects.select_related("exam").filter(access_token=str(token)).first() if token else None
    if reg is None:
        # Removed registration or a mistyped link: a clear message instead of the model name.
        raise NotFound("This link is no longer valid. Contact the STRE exam cell if you think this is a mistake.")
    return reg


def _file_response(field):
    ext = field.name.rsplit(".", 1)[-1].lower()
    return FileResponse(field.open("rb"), content_type=CONTENT_TYPES.get(ext, "application/octet-stream"))


# ---------------------------------------------------------------- public (candidate) endpoints


def payment_mode():
    """Effective mode: online (sirf site checkout, sab automatic) / link / both."""
    mode = getattr(settings, "STRE_PAYMENT_MODE", "")
    if mode not in ("online", "link", "both"):
        mode = "link" if _safe_form_url() else "online"
    if payments.provider() is None:
        return "link"  # gateway keys nahi to sirf link / UPI
    if mode in ("link", "both") and not _safe_form_url() and not getattr(settings, "STRE_UPI_ID", ""):
        return "online"
    return mode


def online_checkout_enabled():
    """Site par 'Pay online' (Cashfree checkout) dikhana hai ya nahi."""
    return payments.provider() is not None and payment_mode() in ("online", "both")


def manual_payment_enabled():
    """Payment link / UPI + Payment ID (admin verify) wala raasta."""
    return payment_mode() in ("link", "both")


def _auto_sync_worker(background=False):
    """background=True sirf alag thread me: tab hi DB connection band karo (request/test ka connection nahi)."""
    from django.db import close_old_connections
    try:
        since = timezone.now() - datetime.timedelta(days=7)
        pending = StreRegistration.objects.select_related("exam").filter(
            status=StreRegistration.Status.PAYMENT_PENDING, payment_method__in=payments.GATEWAY_METHODS, created_at__gte=since,
        ).exclude(gateway_order_id="").order_by("-updated_at")[:50]
        for reg in pending:
            try_auto_confirm(reg)
        # Closed/stuck registrations ko admit-card nahi auto issue kiya jayega.
        for reg in StreRegistration.objects.select_related("exam").filter(status=StreRegistration.Status.PAID)[:50]:
            try:
                after_payment(reg, send_receipt=False)
            except Exception:  # noqa: BLE001
                log.exception("Admit card for %s could not be issued", reg.registration_no)
        cache.set("stre-auto-sync-last", timezone.now().isoformat(), 86400)
    except Exception:  # noqa: BLE001 — background check kabhi request na tode
        log.exception("STRE auto payment sync failed")
    finally:
        if background:
            close_old_connections()


def auto_sync_payments():
    """Queue a guarded gateway (PhonePe / Cashfree) sync; Celery Beat also runs it every two minutes."""
    if not payments.gateway_enabled() or not cache.add("stre-auto-sync-enqueue", 1, 120):
        return
    if getattr(settings, "STRE_EMAIL_SYNC", False):
        _auto_sync_worker()
    else:
        try:
            from .tasks import sync_stre_payments

            sync_stre_payments.delay()
        except Exception:  # noqa: BLE001 — don't break a public request; surface dispatch failure in logs
            cache.delete("stre-auto-sync-enqueue")
            log.exception("Could not queue STRE payment sync")


class PublicInfoView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AtomicScopedRateThrottle]
    throttle_scope = "stre_public_info"

    def get(self, request):
        auto_sync_payments()
        data = cache.get_or_set("stre-public-info", self._cached_payload, timeout=30)
        return Response({
            **data,
            "results_published": StreExam.objects.filter(results_published=True).exists(),
            **self._live_switches(),
            "payment": self._payment_data(),
        })

    @staticmethod
    def _live_switches():
        """Admin switches read live (not cached) so the public menu hides/shows them at once."""
        exam = current_exam()
        if exam is None:
            return {"candidate_login_open": False, "admit_card_open": False}
        regs = StreRegistration.objects.filter(exam=exam)
        return {
            "candidate_login_open": regs.filter(
                login_enabled=True,
                status__in=[StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED],
            ).exists(),
            "admit_card_open": exam.admit_card_open,
        }

    @staticmethod
    def _cached_payload():
        exam = current_exam()
        slots = [] if exam is None else list(
            exam.slots.filter(is_active=True).values("id", "label", "reporting_time", "slot_time", "venue")
        )
        return {
            "exam": None if exam is None else {
                "title": exam.title, "code": exam.code, "exam_date": exam.exam_date, "exam_date_note": exam.exam_date_note, "exam_time": exam.exam_time,
                "last_date": exam.last_date, "fee": exam.fee, "venue": exam.venue, "instructions": exam.instructions,
                "online_window_start": exam.online_window_start, "online_window_end": exam.online_window_end,
            },
            "slots": slots,
            "subjects": list(StreSubject.objects.filter(is_active=True).values_list("name", flat=True)),
            "interest_options": INTEREST_OPTIONS,
        }

    @staticmethod
    def _payment_data():
        return {
            "online": online_checkout_enabled(),
            "provider": payments.provider() if online_checkout_enabled() else None,
            "cashfree_mode": payments.cashfree_mode() if payments.cashfree_enabled() else None,
            "upi_id": getattr(settings, "STRE_UPI_ID", "") if manual_payment_enabled() else "",
            "form_url": _safe_form_url() if manual_payment_enabled() else "",
            "payee_name": getattr(settings, "STRE_PAYEE_NAME", ""),
        }


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser, parsers.JSONParser]

    def post(self, request):
        security.check_captcha_and_turnstile(
            request.data.get("captcha_id"), request.data.get("captcha"),
            request.data.get("turnstile_token"), get_client_ip(request),
        )
        exam = current_exam()
        if exam is None:
            raise ValidationError({"detail": "Registration is closed right now. Please check back later."})
        data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)
        # FormData me interests "interests" (multiple) ya "interests[0]" ke roop me aa sakte hain
        if hasattr(request.data, "getlist"):
            items = request.data.getlist("interests") or [v for k, v in request.data.items() if re.fullmatch(r"interests\[\d+\]", k)]
            data.setlist("interests", items) if hasattr(data, "setlist") else data.__setitem__("interests", items)
        if not data.get("slot"):  # FormData empty string bhejta hai jab koi slot select na ho
            data.pop("slot", None) if hasattr(data, "pop") else None
        serializer = StreRegistrationCreateSerializer(data=data, context={"exam": exam})
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            reg = serializer.save()
            entry = StreEmailLog.objects.create(
                registration=reg, kind=StreEmailLog.Kind.REGISTRATION, to_email=reg.email,
            )
        if getattr(settings, "STRE_EMAIL_SYNC", False):
            run_email_job([entry.pk])
        else:
            # The candidate's application is valid even if the broker is down.
            # run_email_job records failed dispatches for the admin to retry.
            transaction.on_commit(lambda: run_email_job([entry.pk]), robust=True)
        if reg.is_paid:  # free exam: paid status aur roll number only
            after_payment(reg, send_receipt=False)
            reg.refresh_from_db()
        return Response(StrePublicRegistrationSerializer(reg).data, status=201)


def mode_change_block(reg, target=None):
    """Why this candidate cannot switch offline <-> online right now ("" = allowed)."""
    exam = reg.exam
    if reg.status == StreRegistration.Status.CANCELLED:
        return "This registration was cancelled."
    if exam.exam_date and exam.exam_date < timezone.localdate():
        return "The exam date has passed."
    if StreExamSession.objects.filter(registration=reg).exists():
        return "The candidate has already opened the online exam. To change the mode, first reset their exam on the Attendance page (bin button)."
    if StreExamAttendance.objects.filter(registration=reg).exists():
        return "Attendance is already marked. To change the mode, first clear the mark on the Attendance page (bin button)."
    if (target or ("online" if reg.exam_mode != "online" else "offline")) == "online" and not (exam.online_window_start and exam.online_window_end):
        return "The online exam is not offered for this exam yet."
    return ""


class StatusView(APIView):
    """Registration number + date of birth se ya token se status dekho."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    @staticmethod
    def _status_data(reg):
        return {
            "status": reg.status,
            "status_label": reg.get_status_display(),
            "access_token": reg.access_token,
            "registration_no": reg.registration_no,
            "roll_no": reg.roll_no,
            "full_name": reg.full_name,
            "date_of_birth": reg.date_of_birth.isoformat() if reg.date_of_birth else None,
            "amount": reg.amount,
            "payment_method": reg.payment_method,
            "payment_reference": reg.payment_reference or reg.gateway_payment_id or reg.razorpay_payment_id,
            "paid_at": reg.paid_at.isoformat() if reg.paid_at else None,
            "payment_attempts": reg.payment_attempts,
            "last_payment_status": reg.last_payment_status,
            "last_payment_error": reg.last_payment_error,
            "results_published": reg.exam.results_published,
            "exam_mode": reg.exam_mode,
        }

    def post(self, request):
        token = str(request.data.get("token", ""))
        if token:
            reg, _ = try_auto_confirm(_by_token(token))
            return Response(self._status_data(reg))
        security.check_captcha_and_turnstile(
            request.data.get("captcha_id"), request.data.get("captcha"),
            request.data.get("turnstile_token"), get_client_ip(request),
        )
        reg_no = str(request.data.get("registration_no", "")).strip().upper()
        try:
            dob = datetime.date.fromisoformat(str(request.data.get("date_of_birth", "")).strip())
        except ValueError:
            raise ValidationError({"date_of_birth": "Enter your date of birth."})
        reg = StreRegistration.objects.select_related("exam").filter(registration_no=reg_no, date_of_birth=dob).first()
        if reg is None:
            raise ValidationError({"detail": "No registration found with this registration number and date of birth."})
        reg, _ = try_auto_confirm(reg)
        return Response(self._status_data(reg))


class PayOrderView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        if not online_checkout_enabled():
            raise ValidationError({"detail": "Online checkout is turned off. Please pay using the payment link shown on this page."})
        if reg.is_paid or reg.status == StreRegistration.Status.CANCELLED:
            raise ValidationError({"detail": "No payment is due for this registration."})
        if payments.phonepe_enabled():
            # PhonePe merchantOrderId pehle se pata hai, isliye return URL me seedha daal dete hain.
            site = getattr(settings, "SITE_URL", "").rstrip("/")
            try:
                order_id, redirect_url = payments.create_phonepe_order(
                    reg, return_url=f"{site}/stre/status?order={{order_id}}#token={reg.access_token}"
                )
            except payments.PaymentError as exc:
                _record_payment_issue(reg, "failed", f"Could not start: {exc}")
                raise ValidationError({"detail": f"Could not start the payment: {exc}"}) from exc
            reg.gateway_order_id = order_id
            reg.payment_method = "phonepe"
            reg.payment_attempts += 1
            reg.last_payment_status = "started"
            reg.last_payment_error = ""
            reg.status = StreRegistration.Status.PAYMENT_PENDING
            reg.save(update_fields=["gateway_order_id", "payment_method", "payment_attempts", "last_payment_status", "last_payment_error", "status", "updated_at"])
            return Response({"provider": "phonepe", "order_id": order_id, "redirect_url": redirect_url})
        if payments.cashfree_enabled():
            return_url = f"{getattr(settings, 'SITE_URL', '').rstrip('/')}/stre/status?cf_order={{order_id}}#token={reg.access_token}"
            try:
                order_id, session_id = payments.create_cashfree_order(reg, return_url=return_url)
            except payments.PaymentError as exc:
                _record_payment_issue(reg, "failed", f"Could not start: {exc}")
                raise ValidationError({"detail": f"Could not start the payment: {exc}"}) from exc
            reg.gateway_order_id = order_id
            reg.payment_method = "cashfree"
            reg.payment_attempts += 1
            reg.last_payment_status = "started"
            reg.last_payment_error = ""
            # Pehle haath se diya Payment ID (verify nahi hua) -> ab asli online payment se confirm hoga
            reg.status = StreRegistration.Status.PAYMENT_PENDING
            reg.save(update_fields=["gateway_order_id", "payment_method", "payment_attempts", "last_payment_status", "last_payment_error", "status", "updated_at"])
            return Response({"provider": "cashfree", "mode": payments.cashfree_mode(), "order_id": order_id, "payment_session_id": session_id})
        if not payments.razorpay_enabled():
            raise ValidationError({"detail": "Online payment is not available. Pay by UPI and submit the transaction ID."})
        try:
            reg.razorpay_order_id = payments.create_order(reg)
        except payments.PaymentError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        reg.save(update_fields=["razorpay_order_id", "updated_at"])
        return Response({
            "key_id": settings.RAZORPAY_KEY_ID, "order_id": reg.razorpay_order_id, "amount": int(reg.amount * 100),
            "currency": "INR", "name": reg.full_name, "email": reg.email, "mobile": reg.mobile,
            "description": f"{reg.exam.title} — {reg.registration_no}",
        })


class PayVerifyView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        gw_order = str(request.data.get("order_id", "") or request.data.get("cf_order_id", "") or "")
        if gw_order or (reg.payment_method in payments.GATEWAY_METHODS and not request.data.get("razorpay_order_id")):
            return Response(StrePublicRegistrationSerializer(confirm_cashfree(reg, gw_order or reg.gateway_order_id)).data)
        order_id = str(request.data.get("razorpay_order_id", ""))
        payment_id = str(request.data.get("razorpay_payment_id", ""))
        if not reg.razorpay_order_id or order_id != reg.razorpay_order_id or not payments.razorpay_enabled():
            raise ValidationError({"detail": "Payment could not be verified. If money was deducted, contact the exam cell with your registration number."})
        if not payments.verify_signature(order_id, payment_id, request.data.get("razorpay_signature", "")):
            raise ValidationError({"detail": "Payment signature is invalid. If money was deducted, contact the exam cell."})
        paid_now = False
        with transaction.atomic():
            reg = StreRegistration.objects.select_for_update().select_related("exam").get(pk=reg.pk)
            if not reg.is_paid:
                reg.razorpay_payment_id = payment_id
                reg.mark_paid("razorpay", payment_id)
                paid_now = True
        if paid_now:
            after_payment(reg)
            reg.refresh_from_db()
        return Response(StrePublicRegistrationSerializer(reg).data)


def _record_payment_issue(reg, status, error=""):
    StreRegistration.objects.filter(pk=reg.pk).update(last_payment_status=status, last_payment_error=str(error)[:300], updated_at=timezone.now())


class PayFailedView(APIView):
    """Browser me payment window band / fail hui: record rakho (admin 'Payment failed' me dekhe)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        if not reg.is_paid:
            reason = str(request.data.get("reason", "") or "Payment not completed")[:300]
            _record_payment_issue(reg, "cancelled" if "close" in reason.lower() or "cancel" in reason.lower() else "failed", reason)
            reg.refresh_from_db()
        return Response(StrePublicRegistrationSerializer(reg).data)


def confirm_cashfree(reg, order_id):
    """Gateway (PhonePe / Cashfree, reg.payment_method se) se order ka asli haal poochho
    (browser par bharosa nahi) aur PAID ho to seat confirm."""
    if reg.is_paid:
        return reg
    method = reg.payment_method if reg.payment_method in payments.GATEWAY_METHODS else ""
    if not method or not order_id or order_id != reg.gateway_order_id or not payments.gateway_enabled(method):
        raise ValidationError({"detail": "Payment could not be verified for this registration. If money was deducted, contact the exam cell with your registration number."})
    try:
        status, payment_id, amount = payments.fetch_gateway_payment(method, order_id)
    except payments.PaymentError as exc:
        raise ValidationError({"detail": f"Could not check the payment: {exc}"}) from exc
    if status != "PAID":
        _record_payment_issue(reg, "pending" if status == "ACTIVE" else "failed", f"Gateway status: {status or 'unknown'}")
        raise ValidationError({"detail": "Payment is not completed yet. If money was deducted, it will be confirmed automatically in a few minutes." if status == "ACTIVE" else f"Payment {status.lower() or 'failed'}. Please try again."})
    if round(amount, 2) < round(float(reg.amount), 2):
        raise ValidationError({"detail": "Paid amount does not match the fee. Contact the exam cell."})
    with transaction.atomic():
        reg = StreRegistration.objects.select_for_update().select_related("exam").get(pk=reg.pk)
        if reg.is_paid:
            return reg
        reg.gateway_payment_id = payment_id
        reg.last_payment_status = "success"
        reg.last_payment_error = ""
        reg.mark_paid(method, payment_id or order_id)
    after_payment(reg)
    reg.refresh_from_db()
    return reg


def try_auto_confirm(reg, force=False):
    """Cashfree order bana tha par confirm nahi hua (UPI app / browser band / webhook nahi): gateway se poochh ke confirm karo.
    Errors chupchaap ignore; har registration ko 30 sec me ek hi baar check (force ho to hamesha)."""
    if reg.is_paid or reg.payment_method not in payments.GATEWAY_METHODS or not reg.gateway_order_id or not payments.gateway_enabled(reg.payment_method):
        return reg, None
    key = f"stre-cf-check:{reg.pk}"
    if not force and cache.get(key):
        return reg, None
    cache.set(key, 1, 30)
    try:
        return confirm_cashfree(reg, reg.gateway_order_id), "PAID"
    except ValidationError as exc:
        detail = exc.detail.get("detail") if isinstance(exc.detail, dict) else exc.detail
        reg.refresh_from_db()
        return reg, str(detail[0] if isinstance(detail, list) else detail)


class CashfreeWebhookView(APIView):
    """Cashfree server-to-server khabar: browser band ho jaye tab bhi payment confirm ho."""

    permission_classes = [AllowAny]
    authentication_classes = []
    parser_classes = [parsers.JSONParser]
    throttle_classes = [CashfreeWebhookThrottle]

    def post(self, request):
        raw = request.body
        if not payments.cashfree_enabled() or not payments.verify_cashfree_webhook(
            raw, request.headers.get("x-webhook-timestamp", ""), request.headers.get("x-webhook-signature", "")
        ):
            return Response({"detail": "Invalid signature."}, status=400)
        order_id = str(((request.data.get("data") or {}).get("order") or {}).get("order_id", ""))
        reg = StreRegistration.objects.select_related("exam").filter(gateway_order_id=order_id).first() if order_id else None
        if reg and not reg.is_paid:
            try:
                confirm_cashfree(reg, order_id)
            except ValidationError:
                pass  # abhi PAID nahi; agla webhook / candidate verify karega
        return Response({"ok": True})


class PhonePeWebhookView(APIView):
    """Oshitech PhonePe account ka webhook: STRE fee + ERP subscription (checkout.order.*, subscription.*). Authorization header =
    SHA256(username:password) jo PhonePe dashboard me set hai. Payload par bharosa nahi: status API se confirm."""

    permission_classes = [AllowAny]
    authentication_classes = []
    parser_classes = [parsers.JSONParser]
    throttle_classes = [CashfreeWebhookThrottle]

    def post(self, request):
        if not payments.phonepe_enabled() or not phonepe.verify_webhook(request.headers.get("Authorization", "")):
            return Response({"detail": "Invalid signature."}, status=400)
        payload = request.data.get("payload") if isinstance(request.data, dict) else None
        order_id = str((payload or {}).get("merchantOrderId", "") or "")[:60]
        if not order_id.startswith("STRE_"):
            # Oshitech ke PhonePe account ka ek hi webhook: ERP subscription (Autopay) ki khabar wahan bhejo.
            from apps.subscriptions.views import handle_phonepe_event

            handle_phonepe_event(str(request.data.get("event", "")), payload)
            return Response({"ok": True})
        reg = StreRegistration.objects.select_related("exam").filter(gateway_order_id=order_id, payment_method="phonepe").first() if order_id else None
        if reg and not reg.is_paid:
            try:
                confirm_cashfree(reg, order_id)
            except ValidationError:
                pass  # abhi COMPLETED nahi; auto-sync / candidate verify karega
        return Response({"ok": True})


class PayManualView(APIView):
    """UPI se pay karke UTR / transaction ID submit karo; admin verify karega."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        if not manual_payment_enabled():
            raise ValidationError({"detail": "Please pay online on this page. Online payments are confirmed automatically."})
        if reg.is_paid or reg.status == StreRegistration.Status.CANCELLED:
            raise ValidationError({"detail": "No payment is due for this registration."})
        reference = re.sub(r"\s", "", str(request.data.get("reference", ""))).upper()
        if not re.fullmatch(r"[A-Z0-9]{6,30}", reference):
            raise ValidationError({"reference": "Enter the UPI transaction ID / UTR (6–30 letters or numbers)."})
        if StreRegistration.objects.filter(payment_reference=reference).exclude(pk=reg.pk).exists():
            raise ValidationError({"reference": "This transaction ID has already been used for another registration."})
        reg.payment_reference = reference
        reg.payment_method = "manual"  # UPI ya Cashfree payment link; admin verify karega
        reg.status = StreRegistration.Status.PAYMENT_SUBMITTED
        reg.save(update_fields=["payment_reference", "payment_method", "status", "updated_at"])
        return Response(StrePublicRegistrationSerializer(reg).data)


class AdmitCardView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    def post(self, request):
        token = str(request.data.get("token", ""))
        reg = _by_token(token)
        if not reg.roll_no or reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
            raise ValidationError({"detail": "The admit card has not been issued yet."})
        security.check_captcha_and_turnstile(
            request.data.get("captcha_id"), request.data.get("captcha"),
            request.data.get("turnstile_token"), get_client_ip(request),
        )
        if not reg.roll_no or reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
            raise ValidationError({"detail": "The admit card has not been issued yet."})
        exam = reg.exam
        slot = reg.slot
        return Response({
            "registration_no": reg.registration_no, "roll_no": reg.roll_no, "full_name": reg.full_name,
            "father_name": reg.father_name, "email": reg.email, "mobile": reg.mobile, "subject": reg.subject,
            "school_name": reg.school_name, "address": reg.address, "class_level": reg.class_level,
            "aadhaar_last4": reg.aadhaar_last4, "issued_at": reg.admit_card_issued_at,
            "exam": {
                "title": exam.title, "code": exam.code, "exam_date": exam.exam_date, "exam_date_note": exam.exam_date_note,
                "exam_time": (slot.slot_time if slot else "") or exam.exam_time,
                "reporting_time": (slot.reporting_time if slot else None) or exam.reporting_time,
                "venue": (slot.venue if slot else "") or exam.venue, "instructions": exam.instructions,
            },
            "slot_label": slot.label if slot else "",
        })


class AdmitCardDownloadView(APIView):
    """Direct PDF download for candidates with an issued-card access token."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    def post(self, request):
        token = str(request.data.get("token", ""))
        reg = _by_token(token)
        if not reg.roll_no or reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
            raise ValidationError({"detail": "The admit card has not been issued yet."})
        response = HttpResponse(create_admit_card_pdf(reg, getattr(settings, "SITE_URL", "")), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="STRE-Admit-Card-{reg.roll_no}.pdf"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class QuestionPaperDownloadView(APIView):
    """Study-copy PDF of the exam's question bank for offline candidates — same
    questions (text + options, never is_correct) the online exam serves."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    PAID_STATUSES = (StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED)

    def post(self, request):
        token = str(request.data.get("token", ""))
        reg = _by_token(token)
        if reg.exam_mode != "offline":
            raise ValidationError({"detail": "The question paper download is only for offline candidates."})
        if reg.status not in self.PAID_STATUSES:
            raise ValidationError({"detail": "Your payment has not been confirmed yet. Please complete payment first."})
        exam = reg.exam
        from django.db.models import Q
        band = exam_engine.class_band_for_level(reg.class_level)
        questions = list(
            StreQuestion.objects.filter(exam=exam, is_active=True)
            .filter(Q(subject="") | Q(subject__iexact=reg.subject.strip()))
            .filter(Q(class_band="all") | Q(class_band=band))
            .prefetch_related("options")
            .order_by("order", "created_at")
        )
        if not questions:
            raise ValidationError({"detail": "The question paper has not been published yet."})
        response = HttpResponse(create_question_paper_pdf(exam, questions), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="STRE-Question-Paper-{exam.code}.pdf"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class RegistrationDownloadView(APIView):
    """Registration confirmation PDF — available as soon as payment succeeds, from the
    status-check page. Independent of the admit card (issued later, separately)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    PAID_STATUSES = (StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED)

    def post(self, request):
        token = str(request.data.get("token", ""))
        reg = _by_token(token)
        if reg.status == StreRegistration.Status.CANCELLED:
            raise ValidationError({"detail": "This registration was cancelled."})
        # Before payment this is a registration slip (fee pending, no roll number); after, the confirmation.
        response = HttpResponse(create_registration_pdf(reg, getattr(settings, "SITE_URL", "")), content_type="application/pdf")
        kind = "Registration" if reg.status in self.PAID_STATUSES else "Registration-Slip"
        response["Content-Disposition"] = f'attachment; filename="STRE-{kind}-{reg.registration_no}.pdf"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class ReceiptDownloadView(APIView):
    """Dedicated STRE fee payment receipt PDF — available once payment is confirmed."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    PAID_STATUSES = (StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED)

    def post(self, request):
        token = str(request.data.get("token", ""))
        reg = _by_token(token)
        if reg.status == StreRegistration.Status.CANCELLED:
            raise ValidationError({"detail": "This registration was cancelled."})
        if reg.status not in self.PAID_STATUSES:
            raise ValidationError({"detail": "Payment has not been confirmed yet. Receipt is available after payment."})
        response = HttpResponse(create_payment_receipt_pdf(reg, getattr(settings, "SITE_URL", "")), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="STRE-Fee-Receipt-{reg.registration_no}.pdf"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class CandidateFileView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    def get(self, request, token, kind):
        reg = _by_token(token)
        field = reg.photo if kind == "photo" else reg.signature if kind == "signature" else None
        if not field:
            return Response(status=404)
        return _file_response(field)


class VerifyRollView(APIView):
    """Admit card QR verify: sirf naam aur exam."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    def get(self, request, roll_no):
        reg = StreRegistration.objects.select_related("exam").filter(roll_no=str(roll_no).upper(), status=StreRegistration.Status.ADMIT_CARD_ISSUED).first()
        if reg is None:
            return Response({"valid": False}, status=404)
        return Response({"valid": True, "full_name": reg.full_name, "roll_no": reg.roll_no, "exam": reg.exam.title, "exam_date": reg.exam.exam_date})


# ---------------------------------------------------------------- STRE admin portal


class StrePagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 200


class StreExamViewSet(viewsets.ModelViewSet):
    queryset = StreExam.objects.all()
    serializer_class = StreExamSerializer
    permission_classes = [IsAuthenticated, IsStreAdmin]
    pagination_class = StrePagination

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as exc:
            raise ValidationError({"detail": "This exam has registrations and cannot be deleted. Use \"Clear all exam data\" first."}) from exc

    @action(detail=True, methods=["post"], url_path="clear-data")
    def clear_data(self, request, pk=None):
        exam = self.get_object()
        if str(request.data.get("confirm", "")).strip().upper() != exam.code.upper():
            raise ValidationError({"detail": f"Type the exam code {exam.code} to confirm."})
        regs = StreRegistration.objects.filter(exam=exam)
        files = [f for reg in regs for f in (reg.photo, reg.signature) if f]
        files.extend(row.image for row in StreProctorSnapshot.objects.filter(session__registration__exam=exam) if row.image)
        with transaction.atomic():
            tickets = StreSupportTicket.objects.filter(registration__exam=exam).delete()[0]
            counts = {"registrations": regs.count(), "support_tickets": tickets}
            regs.delete()
            StreResult.objects.filter(exam=exam).delete()
        for f in files:
            try:
                f.delete(save=False)
            except Exception:  # noqa: BLE001
                pass
        log_action(request, "stre_exam_data_cleared", exam, counts)
        cache.delete("stre-public-info")
        return Response({"detail": f"Cleared {counts['registrations']} registrations and {counts['support_tickets']} support tickets for {exam.code}.", **counts})


class StreSubjectViewSet(viewsets.ModelViewSet):
    queryset = StreSubject.objects.all()
    serializer_class = StreSubjectSerializer
    permission_classes = [IsAuthenticated, IsStreAdmin]
    pagination_class = StrePagination
    search_fields = ["name"]


class StreExamSlotViewSet(viewsets.ModelViewSet):
    queryset = StreExamSlot.objects.select_related("exam").all()
    serializer_class = StreExamSlotSerializer
    permission_classes = [IsAuthenticated, IsStreAdmin]
    pagination_class = StrePagination
    filterset_fields = ["exam"]


class StreQuestionAdminViewSet(viewsets.ModelViewSet):
    """Online exam ka MCQ question bank — admin yaha exam ke questions + options manage karta hai."""

    queryset = StreQuestion.objects.select_related("exam").prefetch_related("options").all()
    serializer_class = StreQuestionSerializer
    permission_classes = [IsAuthenticated, IsStreAdmin]
    pagination_class = StrePagination
    filterset_fields = ["exam", "is_active", "subject", "section"]

    @action(detail=False, methods=["get"], url_path="import-template")
    def import_template(self, request):
        response = HttpResponse(
            question_import.template_file(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="STRE-Question-Template.xlsx"'
        return response

    @action(detail=False, methods=["post"], url_path="import")
    def import_questions(self, request):
        exam_id = request.data.get("exam")
        exam = get_object_or_404(StreExam, pk=exam_id)
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "Choose the question file."})
        dry_run = str(request.data.get("dry_run", "true")).lower() != "false"
        rows, header_error = question_import.parse_rows(upload)
        if header_error:
            raise ValidationError({"file": header_error})
        question_import.apply_overrides(rows, request.data.get("section", ""), request.data.get("class_band", ""))
        valid, errors = question_import.validate_rows(rows)
        if dry_run or errors:
            return Response({
                "total": len(rows), "valid": len(valid), "invalid": len(errors),
                "errors": errors[:300],
                "preview": [{"question": r["question"], "subject": r.get("subject", ""), "class_band": r.get("class_band", "all"), "section": r.get("section", "General"), "options": r["options"], "correct": r["correct"], "marks": str(r["marks"])} for r in valid[:15]],
            })
        imported = question_import.import_rows(exam, valid)
        log_action(request, "stre_questions_imported", request.user, {"exam": exam.code, "rows": imported, "file": upload.name})
        return Response({"imported": imported, "detail": f"{imported} question(s) imported."})


class ExamTrafficThrottle(SharedNetworkThrottle):
    field = "token"
    scope = "stre_exam"
    network_rate = "6000/min"


class ExamSubmitThrottle(ExamTrafficThrottle):
    scope = "stre_submit"
    network_rate = "1000/min"


class ExamSystemCheckView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ExamTrafficThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        session = exam_engine.record_system_check(reg)
        return Response(StreExamStateSerializer(exam_engine.session_state(session)).data)


class ExamHeartbeatView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ExamTrafficThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        session = exam_engine.record_exam_ping(reg)
        return Response({"status": session.status, "last_seen_at": session.last_seen_at})


class ExamIssueReportView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ExamTrafficThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        session = exam_engine.report_exam_issue(reg, str(request.data.get("note", "")))
        return Response({"detail": "Your issue was sent to the exam cell.", "reported_at": session.issue_reported_at})


class ExamWarningView(APIView):
    """The exam page reports suspicious activity it saw (face missing, extra face, left the
    window or full screen). The count lives on the server so a page reload cannot reset it."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ExamTrafficThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        kind = str(request.data.get("kind", ""))
        session, counted = exam_engine.record_warning(reg, kind)
        return Response({**StreExamStateSerializer(exam_engine.session_state(session)).data,
                         "counted": counted, "message": exam_engine.WARNING_KINDS[kind]})


class StreOnlineMonitorView(APIView):
    permission_classes = [IsAuthenticated, IsStreAdmin]
    throttle_classes = [StreThrottle]

    def get(self, request):
        now = timezone.now()
        qs = StreRegistration.objects.filter(exam_mode="online").exclude(status=StreRegistration.Status.CANCELLED).select_related("exam", "slot", "exam_session").prefetch_related("exam_session__answers")
        exam_id = request.query_params.get("exam")
        if exam_id:
            qs = qs.filter(exam_id=exam_id)
        result = []
        question_counts = {}
        counts = {"total": 0, "not_entered": 0, "opened": 0, "system_check": 0, "in_progress": 0, "active": 0, "disconnected": 0, "expired": 0, "submitted": 0, "issues": 0}
        for reg in qs.order_by("registration_no"):
            session = getattr(reg, "exam_session", None)
            issue_open = bool(session and session.issue_reported_at and not session.issue_resolved_at)
            if session is None:
                state = "not_entered"
            elif session.status in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
                state = "submitted"
            elif session.status == StreExamSession.Status.IN_PROGRESS:
                if session.ends_at and session.ends_at <= now:
                    state = "expired"
                else:
                    state = "active" if session.last_seen_at and now - session.last_seen_at <= datetime.timedelta(seconds=90) else "disconnected"
                counts["in_progress"] += 1
            elif session.system_check_passed_at:
                state = "system_check"
            else:
                state = "opened"
            counts["total"] += 1
            counts[state] += 1
            counts["issues"] += int(issue_open)
            answers = session.answers.all() if session else []
            answered = sum(bool(a.selected_option_id) for a in answers)
            from django.db.models import Q
            band = exam_engine.class_band_for_level(reg.class_level)
            question_key = (reg.exam_id, reg.subject.casefold(), band)
            if question_key not in question_counts:
                question_counts[question_key] = reg.exam.questions.filter(is_active=True).filter(
                    Q(subject="") | Q(subject__iexact=reg.subject.strip())
                ).filter(Q(class_band="all") | Q(class_band=band)).count()
            total_questions = question_counts[question_key]
            result.append({"id": str(reg.pk), "exam_id": str(reg.exam_id), "registration_no": reg.registration_no,
                           "roll_no": reg.roll_no, "name": reg.full_name, "mobile": reg.mobile, "email": reg.email,
                           "school_name": reg.school_name, "class_level": reg.class_level, "slot": reg.slot.label if reg.slot else "",
                           "registration_status": reg.status, "exam_state": state, "session_status": session.status if session else "",
                           "opened_at": session.created_at if session else None, "system_check_at": session.system_check_passed_at if session else None,
                           "started_at": session.started_at if session else None, "last_seen_at": session.last_seen_at if session else None,
                           "submitted_at": session.submitted_at if session else None, "answered": answered, "total_questions": total_questions,
                           "issue_note": session.issue_note if issue_open else "", "issue_reported_at": session.issue_reported_at if issue_open else None,
                           "warning_count": session.warning_count if session else 0,
                           "last_warning": (session.warnings or [])[-1]["kind"] if session and session.warnings else "",
                           "auto_submit_reason": session.auto_submit_reason if session else ""})
        exams = StreExam.objects.filter(pk=exam_id) if exam_id else StreExam.objects.filter(
            pk__in=StreRegistration.objects.filter(exam_mode="online").values("exam_id")
        )
        readiness = [exam_engine.exam_readiness(exam) for exam in exams.order_by("-exam_date")]
        return Response({"counts": counts, "results": result, "readiness": readiness})


class StreOnlineIssueResolveView(APIView):
    permission_classes = [IsAuthenticated, IsStreAdmin]
    throttle_classes = [StreThrottle]

    def post(self, request, registration_id):
        session = get_object_or_404(StreExamSession.objects.select_related("registration"), registration_id=registration_id)
        if not session.issue_reported_at or session.issue_resolved_at:
            raise ValidationError({"detail": "There is no open issue for this candidate."})
        session.issue_resolved_at = timezone.now()
        session.save(update_fields=["issue_resolved_at", "updated_at"])
        log_action(request, "stre_exam_issue_resolved", session.registration, {"registration_no": session.registration.registration_no})
        return Response({"detail": "Issue marked as resolved."})


class StreOnlineAnswerSheetView(APIView):
    """Which questions this candidate attempted, and the option they picked."""

    permission_classes = [IsAuthenticated, IsStreAdmin]
    throttle_classes = [StreThrottle]

    def get(self, request, registration_id):
        session = get_object_or_404(StreExamSession.objects.select_related("registration"), registration_id=registration_id)
        rows = exam_engine.answer_sheet(exam_engine._question_payload(session))
        return Response({"registration_no": session.registration.registration_no, "name": session.registration.full_name,
                         "status": session.status, "answered": sum(r["answered"] for r in rows), "total": len(rows), "questions": rows})


class StreOnlineAttemptResetView(APIView):
    """Clear one candidate's online attempt (answers, camera photos, result, feedback) so they
    can take the exam again — for test runs. The registration itself stays."""

    permission_classes = [IsAuthenticated, IsStreAdmin]
    throttle_classes = [StreThrottle]

    def post(self, request, registration_id):
        reg = get_object_or_404(StreRegistration, pk=registration_id, exam_mode="online")
        session = getattr(reg, "exam_session", None)
        if session is None:
            raise ValidationError({"detail": "This candidate has not opened the exam, so there is nothing to reset."})
        files = [row.image for row in StreProctorSnapshot.objects.filter(session=session) if row.image]
        info = {"registration_no": reg.registration_no, "status": session.status, "score": str(session.score) if session.score is not None else None}
        with transaction.atomic():
            session.delete()
            StreResult.objects.filter(registration=reg).delete()
            StreFeedback.objects.filter(registration=reg).delete()
        for f in files:
            try:
                f.delete(save=False)
            except Exception:  # noqa: BLE001
                pass
        log_action(request, "stre_exam_attempt_reset", reg, info)
        return Response({"detail": "Attempt cleared. The candidate can take the exam again."})


class StreOnlineAttemptExtendView(APIView):
    """Give one candidate extra minutes while their online exam is running."""

    permission_classes = [IsAuthenticated, IsStreAdmin]
    throttle_classes = [StreThrottle]

    def post(self, request, registration_id):
        reg = get_object_or_404(StreRegistration, pk=registration_id, exam_mode="online")
        try:
            minutes = int(request.data.get("minutes"))
        except (TypeError, ValueError):
            raise ValidationError({"minutes": "Enter between 1 and 60 minutes."})
        with transaction.atomic():
            session = StreExamSession.objects.select_for_update().filter(registration=reg).first()
            if session is None:
                raise ValidationError({"detail": "This candidate has not opened the exam."})
            exam_engine.extend_time(session, minutes)
        log_action(request, "stre_exam_time_extended", reg, {"registration_no": reg.registration_no, "minutes": minutes, "ends_at": session.ends_at.isoformat()})
        return Response({"detail": f"{minutes} minute(s) added. New end time: {timezone.localtime(session.ends_at):%I:%M %p}.", "ends_at": session.ends_at})


class SnapshotThrottle(StreThrottle):
    # Keep image traffic out of the shared budget used by answers and submission.
    # Allow 500 candidates at two snapshots per minute, plus retry headroom.
    def get_cache_key(self, request, view):
        return super().get_cache_key(request, view) + "_snapshot"

    def get_rate(self):
        return "75000/hour"


class ExamSnapshotUploadView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [SnapshotThrottle]
    parser_classes = [parsers.MultiPartParser]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        if not reg.is_paid or reg.exam_mode != "online":
            raise Http404
        upload = StreSnapshotUploadSerializer(data=request.data)
        upload.is_valid(raise_exception=True)
        snapshot = None
        try:
            with transaction.atomic():
                session = get_object_or_404(
                    StreExamSession.objects.select_for_update(), registration=reg,
                    status=StreExamSession.Status.IN_PROGRESS, ends_at__gt=timezone.now(),
                )
                if session.snapshots.filter(captured_at__gt=timezone.now() - datetime.timedelta(seconds=20)).exists():
                    return Response({"detail": "Snapshot already received."}, status=429)
                snapshot = StreProctorSnapshot(session=session, image=upload.validated_data["image"])
                snapshot.save()
        except Exception:
            if snapshot and snapshot.image and snapshot.image._committed:
                snapshot.image.delete(save=False)
            raise
        return Response({"detail": "ok"})


class ExamCandidateProfileView(APIView):
    """Candidate data-confirmation step (before the exam pattern/instructions screens):
    name, roll no., photo and signature, resolved from the same access_token as the
    exam itself — no session needs to exist yet. Reuses the existing token+kind file
    route (CandidateFileView) for the actual photo/signature bytes."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ExamTrafficThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        not_ready_reason = None
        try:
            exam_engine.ensure_eligible(reg)
        except ValidationError as exc:
            detail = exc.detail
            not_ready_reason = str(detail.get("detail", detail) if isinstance(detail, dict) else detail)
        data = {
            "full_name": reg.full_name, "roll_no": reg.roll_no or "", "registration_no": reg.registration_no,
            "exam_title": reg.exam.title,
            "photo_url": f"/api/v1/stre/files/{reg.access_token}/photo/" if reg.photo else None,
            "signature_url": f"/api/v1/stre/files/{reg.access_token}/signature/" if reg.signature else None,
            "not_ready_reason": not_ready_reason,
            "pattern": exam_engine.exam_pattern(reg),
        }
        return Response(StreExamCandidateSerializer(data).data)


class ExamSessionStartView(APIView):
    """Candidate apna access_token se online exam start (ya resume) karta hai."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ExamTrafficThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        session = exam_engine.start_session(reg)
        return Response(StreExamStateSerializer(exam_engine.session_state(session)).data)


class ExamSessionStateView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ExamTrafficThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        session = getattr(reg, "exam_session", None)
        if session is None:
            raise ValidationError({"detail": "Exam has not been started yet."})
        return Response(StreExamStateSerializer(exam_engine.session_state(session)).data)


class ExamAnswerSaveView(APIView):
    """Auto-save: ek option select hote hi yaha POST hota hai. No explicit Save button."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ExamTrafficThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        session = getattr(reg, "exam_session", None)
        if session is None:
            raise ValidationError({"detail": "Exam has not been started yet."})
        question_id = request.data.get("question_id")
        selected_option_id = request.data.get("selected_option_id") or None
        if not question_id:
            raise ValidationError({"detail": "question_id is required."})
        exam_engine.save_answer(session, question_id, selected_option_id)
        return Response(StreExamStateSerializer(exam_engine.session_state(session)).data)


class ExamAdvanceSectionView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ExamTrafficThrottle]

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        session = getattr(reg, "exam_session", None)
        if session is None:
            raise ValidationError({"detail": "Exam has not been started yet."})
        session = exam_engine.advance_section(session)
        return Response(StreExamStateSerializer(exam_engine.session_state(session)).data)


class ExamSubmitView(APIView):
    """Exam page time khatam hone par submit karta hai. Time se pehle submit allowed nahi —
    candidate poora time ka exam deta hai; server ka auto-submit sweep backstop hai."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ExamSubmitThrottle]
    # The page's countdown is synced to the server but can reach 0 a moment early.
    EARLY_GRACE = datetime.timedelta(seconds=3)

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        session = getattr(reg, "exam_session", None)
        if session is None:
            raise ValidationError({"detail": "Exam has not been started yet."})
        if (session.status == StreExamSession.Status.IN_PROGRESS and session.ends_at
                and timezone.now() + self.EARLY_GRACE < session.ends_at):
            raise ValidationError({"detail": "The exam submits automatically when the time is over. You cannot submit it early."})
        session = exam_engine.grade_and_submit(session, auto=False)
        return Response(StreExamStateSerializer(exam_engine.session_state(session)).data)


class ExamFeedbackView(APIView):
    """Candidate apna exam-experience feedback de — ek baar hi, submit/auto-submit ke baad email ke link se."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    def get(self, request):
        reg = _by_token(request.query_params.get("token", ""))
        existing = StreFeedback.objects.filter(registration=reg).first()
        return Response({"already_submitted": existing is not None})

    def post(self, request):
        reg = _by_token(request.data.get("token", ""))
        session = getattr(reg, "exam_session", None)
        if session is None or session.status not in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
            raise ValidationError({"detail": "Feedback can only be given after the exam is submitted."})
        if StreFeedback.objects.filter(registration=reg).exists():
            raise ValidationError({"detail": "You have already submitted feedback."})
        serializer = StreFeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        StreFeedback.objects.create(registration=reg, **serializer.validated_data)
        return Response({"detail": "Thank you for your feedback!"}, status=201)


def assign_roll_no(reg):
    """Fee paid hote hi roll number (exam saal + 6 digit, jaise 26000007). Ek baar bana to kabhi nahi badalta."""
    if reg.roll_no or not reg.is_paid:
        return reg
    with transaction.atomic():
        StreExam.objects.select_for_update().filter(pk=reg.exam_id).first()  # ek exam me ek waqt ek hi number bane
        fresh = StreRegistration.objects.select_for_update().get(pk=reg.pk)
        if not fresh.roll_no:
            prefix = f"{fresh.exam.exam_date:%y}"
            seq = StreRegistration.objects.filter(exam=fresh.exam).exclude(roll_no="").count() + 1
            while StreRegistration.objects.filter(roll_no=f"{prefix}{seq:06d}").exists():
                seq += 1
            fresh.roll_no = f"{prefix}{seq:06d}"
            fresh.save(update_fields=["roll_no", "updated_at"])
    reg.roll_no = fresh.roll_no
    return reg


def _issue_admit_card(reg):
    if not reg.is_paid:
        raise ValidationError({"detail": f"{reg.registration_no}: fee is not paid yet."})
    assign_roll_no(reg)
    reg.status = StreRegistration.Status.ADMIT_CARD_ISSUED
    reg.admit_card_issued_at = reg.admit_card_issued_at or timezone.now()
    reg.save(update_fields=["roll_no", "status", "admit_card_issued_at", "updated_at"])


def _send_admit(reg, connection=None, log_entry=None, batch=None):
    if emails.send_admit_card(reg, connection=connection, log_entry=log_entry, batch=batch):
        reg.admit_card_sent_at = timezone.now()
        reg.save(update_fields=["admit_card_sent_at", "updated_at"])
        return True
    return False


def after_payment(reg, send_receipt=True):
    """Fee milte hi roll number aur payment receipt. Admit card admin issue karega."""
    assign_roll_no(reg)
    if send_receipt and reg.amount > 0:
        emails.send_payment_confirmed(reg)


class StreRegistrationAdminViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = StreRegistration.objects.select_related("exam")
    serializer_class = StreAdminRegistrationSerializer
    permission_classes = [IsAuthenticated, IsStreAdmin]
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser]

    def partial_update(self, request, pk=None):
        """Admin candidate ki details theek kare (galti sudhaar)."""
        reg = self.get_object()
        data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)
        if hasattr(request.data, "getlist") and (request.data.getlist("interests") or any(k.startswith("interests[") for k in request.data)):
            items = request.data.getlist("interests") or [v for k, v in request.data.items() if k.startswith("interests[")]
            data.setlist("interests", items)
        serializer = StreAdminRegistrationUpdateSerializer(reg, data=data, partial=True)
        serializer.is_valid(raise_exception=True)
        reg = serializer.save()
        changed = getattr(serializer, "changed_fields", [])
        log_action(request, "stre_registration_edited", reg, {"fields": changed})
        resent = False
        if changed and str(request.data.get("resend_admit_card", "")).lower() in ("1", "true", "yes") and reg.status == StreRegistration.Status.ADMIT_CARD_ISSUED:
            resent = _send_admit(reg)
        out = self.get_serializer(reg).data
        out["changed_fields"] = changed
        out["admit_card_resent"] = resent
        return Response(out)

    def update(self, request, *args, **kwargs):
        return self.partial_update(request, *args, **kwargs)

    def destroy(self, request, pk=None):
        """Galat / duplicate registration hatao (audit log me record)."""
        reg = self.get_object()
        info = {"registration_no": reg.registration_no, "email": reg.email, "status": reg.status, "roll_no": reg.roll_no}
        log_action(request, "stre_registration_deleted", reg, info)
        files = [f for f in (reg.photo, reg.signature) if f]
        files.extend(row.image for row in StreProctorSnapshot.objects.filter(session__registration=reg))
        reg.delete()
        for f in files:
            try:
                f.delete(save=False)
            except Exception:  # noqa: BLE001
                pass
        return Response(status=204)

    @action(detail=False, methods=["get"], url_path="attendance")
    def attendance(self, request):
        """One sheet for every application; online presence comes from exam start."""
        qs = StreRegistration.objects.select_related("exam", "slot", "attendance", "exam_session")
        exam_id = request.query_params.get("exam")
        if exam_id:
            qs = qs.filter(exam_id=exam_id)
        mode = request.query_params.get("mode", "")
        if mode in ("online", "offline"):
            qs = qs.filter(exam_mode=mode)
        rows = []
        counts = {"total": 0, "eligible": 0, "online": 0, "offline": 0, "present": 0, "absent": 0, "pending": 0, "cancelled": 0, "paid": 0}
        for reg in qs.order_by("exam__exam_date", "registration_no"):
            session = getattr(reg, "exam_session", None)
            mark = getattr(reg, "attendance", None)
            online_started = bool(session and session.started_at)
            state = "present" if online_started else (mark.status if mark else "pending")
            if online_started:
                marked_at = session.started_at
                source = "online"
            else:
                marked_at = mark.marked_at if mark else None
                source = mark.source if mark else ""
            counts["total"] += 1
            counts[reg.exam_mode] += 1
            counts[state] += 1
            counts["cancelled"] += int(reg.status == StreRegistration.Status.CANCELLED)
            counts["paid"] += int(reg.is_paid)
            counts["eligible"] += int(reg.is_paid and reg.status != StreRegistration.Status.CANCELLED)
            rows.append({"id": str(reg.id), "exam_id": str(reg.exam_id), "exam": reg.exam.title,
                         "registration_no": reg.registration_no, "roll_no": reg.roll_no,
                         "name": reg.full_name, "school_name": reg.school_name, "class_level": reg.class_level,
                         "subject": reg.subject, "exam_mode": reg.exam_mode, "slot": reg.slot.label if reg.slot else "",
                         "registration_status": reg.status, "attendance": state, "attendance_source": source,
                         "marked_at": marked_at, "session_status": session.status if session else "not_started"})
        return Response({"counts": counts, "results": rows})

    @action(detail=False, methods=["get"], url_path="attendance/pdf")
    def attendance_pdf(self, request):
        exam_id = request.query_params.get("exam")
        if not exam_id:
            raise ValidationError({"exam": "Select an exam first."})
        exam = get_object_or_404(StreExam, pk=exam_id)
        mode = request.query_params.get("mode", "all")
        if mode not in ("all", "online", "offline"):
            raise ValidationError({"mode": "Choose all, online, or offline."})
        data = self.attendance(request).data
        content = create_attendance_sheet_pdf(exam, data["results"], data["counts"], mode)
        filename = f"{exam.code.lower()}-{mode}-attendance.pdf"
        return FileResponse(BytesIO(content), as_attachment=True, filename=filename, content_type="application/pdf")

    @action(detail=True, methods=["post"], url_path="attendance")
    def mark_attendance(self, request, pk=None):
        reg = self.get_object()
        state = str(request.data.get("status", "")).lower()
        if state not in (StreExamAttendance.Status.PRESENT, StreExamAttendance.Status.ABSENT):
            raise ValidationError({"status": "Choose present or absent."})
        mark, _ = StreExamAttendance.objects.update_or_create(
            registration=reg,
            defaults={"status": state, "source": StreExamAttendance.Source.ADMIN,
                      "note": str(request.data.get("note", ""))[:200], "marked_at": timezone.now()},
        )
        log_action(request, "stre_exam_attendance_marked", reg, {"status": state, "exam_mode": reg.exam_mode})
        return Response({"id": str(reg.id), "attendance": mark.status, "attendance_source": mark.source, "marked_at": mark.marked_at})

    @mark_attendance.mapping.delete
    def clear_attendance(self, request, pk=None):
        reg = self.get_object()
        snapshots = [row.image for row in StreProctorSnapshot.objects.filter(session__registration=reg) if row.image]
        with transaction.atomic():
            marks = StreExamAttendance.objects.filter(registration=reg).delete()[0]
            sessions = StreExamSession.objects.filter(registration=reg).delete()[0] if reg.exam_mode == "online" else 0
        if not (marks or sessions):
            raise ValidationError({"detail": "There is no attendance or online exam session to clear."})
        for f in snapshots:
            try:
                f.delete(save=False)
            except Exception:  # noqa: BLE001
                pass
        log_action(request, "stre_exam_attendance_cleared", reg, {"registration_no": reg.registration_no, "online_session_reset": bool(sessions)})
        return Response(status=204)
    pagination_class = StrePagination
    filterset_fields = ["exam", "status", "subject"]
    search_fields = ["registration_no", "roll_no", "first_name", "last_name", "email", "mobile", "father_name", "payment_reference"]

    def list(self, request, *args, **kwargs):
        auto_sync_payments()
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get("payment_issue") == "failed":
            return qs.filter(status=StreRegistration.Status.PAYMENT_PENDING, last_payment_status__in=["failed", "cancelled"])
        # List/stats me har candidate dikhta hai (unpaid bhi, "Unpaid" pill + Record payment ke saath).
        # Export me online ke adhoore (unpaid) attempt nahi; offline wale cash dete hain, isliye rehte hain.
        if self.action == "export" and params.get("status") != StreRegistration.Status.PAYMENT_PENDING:
            qs = qs.exclude(status=StreRegistration.Status.PAYMENT_PENDING, exam_mode="online")
        return qs

    MANUAL_METHODS = ("cash", "upi", "bank", "cheque", "offline", "other")

    ONLINE_METHODS = ("phonepe", "cashfree", "razorpay")

    @action(detail=True, methods=["get"], url_path="receipt")
    def receipt(self, request, pk=None):
        reg = self.get_object()
        if reg.status not in (StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED):
            raise ValidationError({"detail": "Payment has not been confirmed yet. Receipt is available after payment."})
        response = HttpResponse(create_payment_receipt_pdf(reg, getattr(settings, "SITE_URL", "")), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="STRE-Fee-Receipt-{reg.registration_no}.pdf"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @action(detail=False, methods=["get"], url_path="payments")
    def payments(self, request):
        """Fee ledger: every received payment, who paid, how, when, and which admin recorded it.
        Filters: exam, method (cash/upi/bank/cheque/other/offline/online), mode, from/to (paid date), q."""
        from apps.core.models import AuditLog

        p = request.query_params
        qs = StreRegistration.objects.select_related("exam").filter(paid_at__isnull=False).exclude(status=StreRegistration.Status.CANCELLED)
        if p.get("exam"):
            qs = qs.filter(exam_id=p["exam"])
        method = (p.get("method") or "").strip().lower()
        if method == "online":
            qs = qs.filter(payment_method__in=self.ONLINE_METHODS)
        elif method == "manual":
            qs = qs.exclude(payment_method__in=self.ONLINE_METHODS)
        elif method:
            qs = qs.filter(payment_method=method)
        if p.get("mode") in ("online", "offline"):
            qs = qs.filter(exam_mode=p["mode"])
        for key, lookup in (("from", "paid_at__date__gte"), ("to", "paid_at__date__lte")):
            if p.get(key):
                try:
                    qs = qs.filter(**{lookup: datetime.date.fromisoformat(p[key])})
                except ValueError:
                    raise ValidationError({key: "Use a date like 2027-01-31."})
        q = (p.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(registration_no__icontains=q)
                           | Q(roll_no__icontains=q) | Q(mobile__icontains=q) | Q(payment_reference__icontains=q))
        qs = qs.order_by("-paid_at")
        totals = qs.aggregate(amount=Sum("amount"), count=Count("id"))
        by_method = {row["payment_method"] or "other": {"count": row["n"], "amount": row["total"] or 0}
                     for row in qs.values("payment_method").annotate(n=Count("id"), total=Sum("amount"))}
        rows = list(qs if p.get("export") == "csv" else qs[:2000])
        logs = AuditLog.objects.filter(action="stre_payment_verified", model="StreRegistration",
                                       object_id__in=[str(r.pk) for r in rows]).select_related("user").order_by("created_at")
        recorded = {}
        for log in logs:
            user = log.user
            recorded[log.object_id] = (user.get_full_name() or user.email) if user else "Admin"
        from .registration_slip_layout import METHOD_LABELS

        results = [{
            "id": str(r.pk), "registration_no": r.registration_no, "roll_no": r.roll_no, "name": r.full_name,
            "mobile": r.mobile, "exam_title": r.exam.title, "exam_mode": r.exam_mode, "amount": r.amount,
            "method": r.payment_method, "method_label": METHOD_LABELS.get(r.payment_method or "", (r.payment_method or "-").title()),
            "reference": r.payment_reference or r.razorpay_payment_id or "", "paid_at": r.paid_at, "status": r.status,
            "recorded_by": "Online gateway" if r.payment_method in self.ONLINE_METHODS else recorded.get(str(r.pk), "-"),
        } for r in rows]
        if p.get("export") == "csv":
            from apps.core.csv_export import csv_download

            return csv_download("stre-fee-payments.csv",
                                ["Paid on", "Registration no", "Roll no", "Name", "Mobile", "Exam mode", "Amount", "Method", "Receipt / reference", "Recorded by"],
                                [[timezone.localtime(r["paid_at"]).strftime("%d-%m-%Y %H:%M"), r["registration_no"], r["roll_no"], r["name"], r["mobile"],
                                  r["exam_mode"], r["amount"], r["method_label"], r["reference"], r["recorded_by"]] for r in results])
        return Response({"count": totals["count"] or 0, "total_amount": totals["amount"] or 0, "by_method": by_method,
                         "truncated": (totals["count"] or 0) > len(rows), "results": results})

    @action(detail=True, methods=["post"], url_path="change-mode")
    def change_mode(self, request, pk=None):
        """Only the exam cell moves a candidate between the centre (offline) and the online exam."""
        reg = self.get_object()
        target = str(request.data.get("exam_mode", "")).strip().lower()
        if target not in ("online", "offline"):
            raise ValidationError({"exam_mode": "Choose online or offline."})
        if target != reg.exam_mode:
            blocked = mode_change_block(reg, target)
            if blocked:
                raise ValidationError({"detail": blocked})
            old = reg.exam_mode
            reg.exam_mode = target
            reg.save(update_fields=["exam_mode", "updated_at"])
            log_action(request, "stre_exam_mode_changed", reg, {"from": old, "to": target})
        return Response(self.get_serializer(reg).data)

    @action(detail=True, methods=["post"], url_path="mark-paid")
    def mark_paid(self, request, pk=None):
        reg = self.get_object()
        if reg.is_paid:
            raise ValidationError({"detail": "Already marked as paid."})
        method = str(request.data.get("method", "")).strip().lower()
        if method and method not in self.MANUAL_METHODS:
            raise ValidationError({"method": f"Choose one of: {', '.join(self.MANUAL_METHODS)}."})
        reg.mark_paid(method or reg.payment_method or "offline", str(request.data.get("reference", "")).strip()[:100])
        log_action(request, "stre_payment_verified", reg, {"method": reg.payment_method})
        after_payment(reg)
        reg.refresh_from_db()
        sent = None
        # "Issue admit card now": everything is ready the moment the exam cell takes the fee.
        if str(request.data.get("issue_admit_card", "")).lower() in ("1", "true", "yes") and reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
            _issue_admit_card(reg)
            sent = _send_admit(reg)
            log_action(request, "stre_admit_card_issued", reg)
            reg.refresh_from_db()
        data = self.get_serializer(reg).data
        data["email_sent"] = sent
        return Response(data)

    @action(detail=True, methods=["post"], url_path="check-payment")
    def check_payment(self, request, pk=None):
        """Gateway (PhonePe / Cashfree) se is registration ka payment abhi check karo."""
        reg = self.get_object()
        if reg.is_paid:
            return Response({**self.get_serializer(reg).data, "message": "Payment is already confirmed."})
        if reg.payment_method not in payments.GATEWAY_METHODS or not reg.gateway_order_id:
            raise ValidationError({"detail": "This candidate has not started an online payment yet."})
        label = payments.gateway_label(reg.payment_method)
        reg, note = try_auto_confirm(reg, force=True)
        if reg.is_paid:
            log_action(request, "stre_payment_synced", reg, {"order": reg.gateway_order_id})
            return Response({**self.get_serializer(reg).data, "message": f"Payment found on {label} and confirmed. Confirmation email sent."})
        raise ValidationError({"detail": note or f"Payment is not completed on {label} yet."})

    @action(detail=False, methods=["post"], url_path="sync-payments")
    def sync_payments(self, request):
        """Saare pending gateway (PhonePe / Cashfree) orders ek saath check karo."""
        if not payments.gateway_enabled():
            raise ValidationError({"detail": "No online payment gateway is configured."})
        pending = StreRegistration.objects.select_related("exam").filter(
            status=StreRegistration.Status.PAYMENT_PENDING, payment_method__in=payments.GATEWAY_METHODS
        ).exclude(gateway_order_id="").order_by("-updated_at")[:100]
        confirmed = []
        for reg in pending:
            reg, _ = try_auto_confirm(reg, force=True)
            if reg.is_paid:
                confirmed.append(reg.registration_no)
        if confirmed:
            log_action(request, "stre_payments_synced", request.user, {"confirmed": confirmed})
        n = len(confirmed)
        return Response({"checked": len(pending), "confirmed": confirmed, "detail": f"Checked {len(pending)} pending online payment(s). {n} confirmed{': ' + ', '.join(confirmed) if n else ''}."})

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        reg = self.get_object()
        reg.status = StreRegistration.Status.CANCELLED
        reg.admin_note = str(request.data.get("note", ""))[:300]
        reg.save(update_fields=["status", "admin_note", "updated_at"])
        log_action(request, "stre_registration_cancelled", reg)
        return Response(self.get_serializer(reg).data)

    @action(detail=True, methods=["post"], url_path="issue-admit-card")
    def issue_admit_card(self, request, pk=None):
        reg = self.get_object()
        _issue_admit_card(reg)
        sent = _send_admit(reg) if str(request.data.get("send", "true")).lower() in ("1", "true", "yes") else False
        log_action(request, "stre_admit_card_issued", reg)
        data = self.get_serializer(reg).data
        data["email_sent"] = sent
        return Response(data)

    @action(detail=True, methods=["post"], url_path="send-admit-card")
    def send_admit_card(self, request, pk=None):
        reg = self.get_object()
        if reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
            raise ValidationError({"detail": "Issue the admit card first."})
        if not _send_admit(reg):
            raise ValidationError({"detail": "The email could not be sent. Check the email settings and try again."})
        return Response({"detail": f"Admit card emailed to {reg.email}."})

    @action(detail=False, methods=["post"], url_path="generate-admit-cards")
    def generate_admit_cards(self, request):
        exam = get_object_or_404(StreExam, pk=request.data.get("exam"))
        send = str(request.data.get("send", "true")).lower() in ("1", "true", "yes")
        pending = StreRegistration.objects.filter(exam=exam, status=StreRegistration.Status.PAID).order_by("created_at")
        issued = sent = 0
        for reg in pending:
            with transaction.atomic():
                _issue_admit_card(reg)
            issued += 1
            if send and _send_admit(reg):
                sent += 1
        log_action(request, "stre_admit_cards_generated", exam, {"created": issued})
        return Response({"issued": issued, "emailed": sent, "detail": f"{issued} admit cards generated, {sent} emailed."})

    @action(detail=False, methods=["post"], url_path="send-pending-admit-cards")
    def send_pending_admit_cards(self, request):
        exam = get_object_or_404(StreExam, pk=request.data.get("exam"))
        regs = StreRegistration.objects.filter(exam=exam, status=StreRegistration.Status.ADMIT_CARD_ISSUED, admit_card_sent_at__isnull=True)
        sent = sum(1 for reg in regs if _send_admit(reg))
        return Response({"emailed": sent, "detail": f"{sent} admit cards emailed."})

    @action(detail=False, methods=["post"], url_path="bulk-set-login")
    def bulk_set_login(self, request):
        exam = get_object_or_404(StreExam, pk=request.data.get("exam"))
        enabled = str(request.data.get("enabled", "true")).lower() in ("1", "true", "yes")
        regs = StreRegistration.objects.filter(
            exam=exam,
            status__in=[StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED],
        ).exclude(login_enabled=enabled)
        updated = regs.update(login_enabled=enabled)
        log_action(request, "stre_bulk_login_enabled" if enabled else "stre_bulk_login_disabled", exam, {"updated": updated})
        verb = "enabled" if enabled else "disabled"
        return Response({"updated": updated, "detail": f"Candidate portal login {verb} for {updated} candidate{'s' if updated != 1 else ''}."})

    @action(detail=True, methods=["get"])
    def snapshots(self, request, pk=None):
        reg = self.get_object()
        rows = StreProctorSnapshot.objects.filter(session__registration=reg).order_by("captured_at")
        return Response([{
            "id": row.pk, "captured_at": row.captured_at,
            "url": f"/api/v1/stre/admin/registrations/{reg.pk}/snapshots/{row.pk}/",
        } for row in rows], headers={"Cache-Control": "private, no-store"})

    @action(detail=True, methods=["get"], url_path=r"snapshots/(?P<snapshot_id>[0-9a-fA-F-]{36})")
    def snapshot_file(self, request, pk=None, snapshot_id=None):
        from uuid import UUID

        reg = self.get_object()
        try:
            snapshot_id = UUID(snapshot_id)
        except ValueError as exc:
            raise Http404 from exc
        row = get_object_or_404(StreProctorSnapshot, session__registration=reg, pk=snapshot_id)
        try:
            response = _file_response(row.image)
        except FileNotFoundError as exc:
            raise Http404 from exc
        response["Cache-Control"] = "private, no-store"
        return response

    @action(detail=True, methods=["get"], url_path=r"file/(?P<kind>photo|signature)")
    def file(self, request, pk=None, kind=None):
        reg = self.get_object()
        field = reg.photo if kind == "photo" else reg.signature
        if not field:
            return Response(status=404)
        return _file_response(field)

    @action(detail=False, methods=["get"])
    def stats(self, request):
        qs = self.filter_queryset(self.get_queryset())
        by_status = dict(qs.values_list("status").annotate(n=Count("id")).values_list("status", "n"))
        collected = qs.filter(status__in=[StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED]).aggregate(t=Sum("amount"))["t"] or 0
        unpaid_qs = qs.filter(status=StreRegistration.Status.PAYMENT_PENDING)
        failed = unpaid_qs.filter(last_payment_status__in=["failed", "cancelled"]).count()
        by_status["payment_pending"] = unpaid_qs.count()
        email_failed = StreEmailLog.objects.filter(registration__in=qs, status=StreEmailLog.Status.FAILED).count()
        total = qs.count()
        login_eligible_qs = qs.filter(status__in=[StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED])
        login_eligible = login_eligible_qs.count()
        login_enabled = login_eligible_qs.filter(login_enabled=True).count()
        return Response({"total": total, "by_status": by_status, "collected": collected, "payment_failed": failed, "email_failed": email_failed,
                         "auto_sync": payments.gateway_enabled(), "last_payment_check": cache.get("stre-auto-sync-last"),
                         "login_eligible": login_eligible, "login_enabled": login_enabled})

    @action(detail=False, methods=["get"])
    def export(self, request):
        qs = self.filter_queryset(self.get_queryset())
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="stre-registrations.csv"'
        response.write("﻿")  # Excel ke liye UTF-8 BOM
        writer = csv.writer(response)
        writer.writerow(["Registration no", "Roll no", "First name", "Last name", "Father's name", "Gender", "Caste category", "State", "Class / Qualification", "School / College", "Address", "Email", "Mobile", "Subject", "Interests", "Aim of life", "Status", "Amount", "Payment ref", "Registered on"])
        for r in qs:
            writer.writerow([r.registration_no, r.roll_no, r.first_name, r.last_name, r.father_name, r.get_gender_display(), r.get_caste_category_display(), r.get_state_code_display(), class_level_label(r.class_level), r.school_name, r.address, r.email, r.mobile, r.subject, ", ".join(r.interests), r.aim_of_life, r.get_status_display(), r.amount, r.payment_reference or r.razorpay_payment_id, r.created_at.strftime("%d-%m-%Y %H:%M")])
        return response


class StreDashboardView(APIView):
    permission_classes = [IsAuthenticated, IsStreAdmin]

    def get(self, request):
        auto_sync_payments()
        today = timezone.localdate()
        # Har registration gina jaata hai; bina fees wale "Fee pending" card me bhi dikhte hain.
        regs = StreRegistration.objects.all()
        unpaid = StreRegistration.objects.filter(status=StreRegistration.Status.PAYMENT_PENDING)
        return Response({
            "exams": StreExam.objects.count(),
            "open_exam": StreExamSerializer(current_exam()).data if current_exam() else None,
            "closed_exams": [
                {
                    "id": str(e.pk), "title": e.title, "code": e.code, "last_date": e.last_date,
                    "reason": "Registration is switched off" if not e.registration_open else f"Last date ({e.last_date:%d %b %Y}) has passed",
                }
                for e in StreExam.objects.filter(exam_date__gte=today - datetime.timedelta(days=30)).order_by("-exam_date")[:5]
                if not e.is_accepting
            ],
            "registrations": regs.count(),
            "support_open": StreSupportTicket.objects.exclude(status=StreSupportTicket.Status.RESOLVED).count(),
            "today": regs.filter(created_at__date=today).count(),
            "payment_pending": unpaid.count(),
            "to_verify": regs.filter(status=StreRegistration.Status.PAYMENT_SUBMITTED).count(),
            "paid": regs.filter(status=StreRegistration.Status.PAID).count(),
            "admit_cards": regs.filter(status=StreRegistration.Status.ADMIT_CARD_ISSUED).count(),
            "collected": regs.filter(Q(status=StreRegistration.Status.PAID) | Q(status=StreRegistration.Status.ADMIT_CARD_ISSUED)).aggregate(t=Sum("amount"))["t"] or 0,
        })


class StreEmailStatusView(APIView):
    """Email setting ka haal + test email (STRE admin ke liye)."""

    permission_classes = [IsAuthenticated, IsStreAdmin]

    def _status(self):
        backend = settings.EMAIL_BACKEND.rsplit(".", 1)[-1].replace("EmailBackend", "").lower() or "smtp"
        real = backend == "smtp"
        return {
            "mode": "smtp" if real else backend,
            "sends_real_email": real and bool(settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD),
            "host": settings.EMAIL_HOST if real else "",
            "user": settings.EMAIL_HOST_USER if real else "",
            "from_email": getattr(settings, "STRE_FROM_EMAIL", None) or settings.DEFAULT_FROM_EMAIL,
            "site_url": getattr(settings, "SITE_URL", ""),
        }

    def get(self, request):
        return Response(self._status())

    def post(self, request):
        to = str(request.data.get("to") or request.user.email).strip()
        from django.core.validators import validate_email
        from django.core.exceptions import ValidationError as DjangoValidationError

        try:
            validate_email(to)
        except DjangoValidationError as exc:
            raise ValidationError({"to": "Enter a valid email address."}) from exc
        try:
            emails.send_test_email(to)
        except Exception as exc:  # noqa: BLE001 — SMTP ki asli wajah admin ko dikhao
            raise ValidationError({"detail": f"Email could not be sent: {exc}"}) from exc
        status = self._status()
        note = "" if status["sends_real_email"] else " (development mode: printed in the backend terminal, not delivered)"
        return Response({"detail": f"Test email sent to {to}{note}.", **status})



# ---------------------------------------------------------------- bulk email (background)


def _process_email_logs(log_ids, background=False):
    """Ek SMTP connection se queue ki saari mails bhejo; har mail ka status log me."""
    from django.core.mail import get_connection
    from django.db import close_old_connections

    if background:
        close_old_connections()
    connection = None
    try:
        connection = get_connection(fail_silently=False)
        try:
            connection.open()
        except Exception:  # noqa: BLE001 — connection na khule to har mail khud koshish karegi
            connection = None
        for log_entry in StreEmailLog.objects.select_related("registration__exam").filter(
            pk__in=log_ids, status=StreEmailLog.Status.QUEUED,
        ):
            reg = log_entry.registration
            if log_entry.kind == StreEmailLog.Kind.ADMIT_CARD:
                if reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
                    log_entry.status = StreEmailLog.Status.FAILED
                    log_entry.error = "Admit card is not issued for this candidate."
                    log_entry.save(update_fields=["status", "error"])
                    continue
                _send_admit(reg, connection=connection, log_entry=log_entry)
            else:
                emails.deliver(reg, log_entry.kind, subject=log_entry.subject, message=log_entry.message, connection=connection, log_entry=log_entry)
    finally:
        if connection is not None:
            try:
                connection.close()
            except Exception:  # noqa: BLE001
                pass
        if background:
            close_old_connections()


def run_email_job(log_ids):
    """Send synchronously in tests; queue bulk email delivery in production."""
    if not log_ids:
        return
    if getattr(settings, "STRE_EMAIL_SYNC", False):
        _process_email_logs(log_ids)
        return
    try:
        from .tasks import process_stre_email_logs

        process_stre_email_logs.delay([str(log_id) for log_id in log_ids])
    except Exception as exc:  # noqa: BLE001 — mark logs failed and report queue failures to the admin
        StreEmailLog.objects.filter(pk__in=log_ids, status=StreEmailLog.Status.QUEUED).update(
            status=StreEmailLog.Status.FAILED,
            error=f"Celery queue error: {exc}"[:500],
        )
        log.exception("Could not queue STRE email delivery")
        raise ValidationError({"detail": "Emails could not be queued. Check the Celery/Redis service and retry."}) from exc


class StreBulkEmailView(APIView):
    """Ek click: sabko admit card / announcement mail. Fail wale 'Failed' section me."""

    permission_classes = [IsAuthenticated, IsStreAdmin]

    def post(self, request):
        import uuid as _uuid

        exam = get_object_or_404(StreExam, pk=request.data.get("exam"))
        kind = str(request.data.get("kind", ""))
        batch = _uuid.uuid4()
        regs = StreRegistration.objects.filter(exam=exam).exclude(status=StreRegistration.Status.CANCELLED)
        issued = 0
        subject = message = ""
        if kind == "admit_card":
            # Paid candidates ka admit card issue karo (admin ke kehne par), phir sabko mail
            if str(request.data.get("issue", "true")).lower() in ("1", "true", "yes"):
                for reg in regs.filter(status=StreRegistration.Status.PAID).order_by("created_at"):
                    with transaction.atomic():
                        _issue_admit_card(reg)
                    issued += 1
            targets = regs.filter(status=StreRegistration.Status.ADMIT_CARD_ISSUED)
            if str(request.data.get("only_unsent", "false")).lower() in ("1", "true", "yes"):
                targets = targets.filter(admit_card_sent_at__isnull=True)
        elif kind == "announcement":
            subject = str(request.data.get("subject", "")).strip()[:200]
            message = str(request.data.get("message", "")).strip()[:5000]
            if len(subject) < 3 or len(message) < 5:
                raise ValidationError({"subject": "Enter a subject and a message."} if len(subject) < 3 else {"message": "Write the message to send."})
            audience = str(request.data.get("audience", "all"))
            targets = regs.exclude(status=StreRegistration.Status.PAYMENT_PENDING)  # "all" = confirmed candidates
            if audience in {c for c, _ in StreRegistration.Status.choices}:
                targets = regs.filter(status=audience)
        else:
            raise ValidationError({"kind": "Choose admit_card or announcement."})
        logs = StreEmailLog.objects.bulk_create([
            StreEmailLog(registration=r, kind=kind, subject=subject, message=message, to_email=r.email, batch=batch)
            for r in targets
        ])
        log_action(request, "stre_bulk_email", exam, {"count": len(logs), "kind": kind})
        run_email_job([entry.pk for entry in logs])
        return Response({
            "batch": str(batch), "queued": len(logs), "issued": issued,
            "detail": f"{len(logs)} emails are being sent" + (f" ({issued} new admit cards issued)" if issued else "") + ".",
        })


class StreEmailLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = StreEmailLog.objects.select_related("registration")
    serializer_class = StreEmailLogSerializer
    permission_classes = [IsAuthenticated, IsStreAdmin]
    pagination_class = StrePagination
    filterset_fields = ["status", "kind", "batch", "registration__exam"]
    search_fields = ["to_email", "registration__registration_no", "registration__first_name", "registration__last_name"]

    @action(detail=False, methods=["get"])
    def summary(self, request):
        qs = self.filter_queryset(self.get_queryset())
        counts = dict(qs.values_list("status").annotate(n=Count("id")).values_list("status", "n"))
        return Response({"queued": counts.get("queued", 0), "sent": counts.get("sent", 0), "failed": counts.get("failed", 0), "total": qs.count()})

    @action(detail=True, methods=["post"])
    def resend(self, request, pk=None):
        entry = self.get_object()
        entry.status = StreEmailLog.Status.QUEUED
        entry.save(update_fields=["status"])
        _process_email_logs([entry.pk])
        entry.refresh_from_db()
        if entry.status != StreEmailLog.Status.SENT:
            raise ValidationError({"detail": f"Could not send to {entry.to_email}: {entry.error or 'unknown error'}"})
        return Response({"detail": f"Email sent to {entry.to_email}.", **self.get_serializer(entry).data})

    @action(detail=False, methods=["post"], url_path="resend-failed")
    def resend_failed(self, request):
        qs = StreEmailLog.objects.filter(status=StreEmailLog.Status.FAILED)
        if request.data.get("exam"):
            qs = qs.filter(registration__exam_id=request.data.get("exam"))
        ids = list(qs.values_list("pk", flat=True))
        StreEmailLog.objects.filter(pk__in=ids).update(status=StreEmailLog.Status.QUEUED)
        run_email_job(ids)
        return Response({"queued": len(ids), "detail": f"Resending {len(ids)} failed emails."})


class StreFeedbackAdminViewSet(viewsets.ModelViewSet):
    """Candidates ka exam-feedback — admin dekh aur delete kar sakta hai, edit nahi."""

    http_method_names = ["get", "delete", "head", "options"]
    queryset = StreFeedback.objects.select_related("registration", "registration__exam")
    serializer_class = StreFeedbackAdminSerializer
    permission_classes = [IsAuthenticated, IsStreAdmin]
    pagination_class = StrePagination
    filterset_fields = ["registration__exam", "rating", "design_rating"]
    search_fields = ["registration__registration_no", "registration__roll_no", "registration__first_name", "registration__last_name"]
    ordering = ["-submitted_at"]

    def perform_destroy(self, instance):
        log_action(self.request, "stre_feedback_deleted", instance.registration, {"registration_no": instance.registration.registration_no})
        instance.delete()


# ---------------------------------------------------------------- support + notices


class StreSupportCreateView(APIView):
    """Candidate apni samasya bheje (bina login)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreThrottle]

    def post(self, request):
        security.check_captcha_and_turnstile(
            request.data.get("captcha_id"), request.data.get("captcha"),
            request.data.get("turnstile_token"), get_client_ip(request),
        )
        serializer = StreSupportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = serializer.save()
        emails.send_support_ack(ticket)
        return Response({"ticket_no": ticket.ticket_no, "detail": f"Request {ticket.ticket_no} received. We will reply on {ticket.email}."}, status=201)


class StreSupportAdminViewSet(viewsets.ModelViewSet):
    queryset = StreSupportTicket.objects.select_related("registration")
    serializer_class = StreSupportTicketSerializer
    permission_classes = [IsAuthenticated, IsStreAdmin]
    pagination_class = StrePagination
    http_method_names = ["get", "patch", "delete", "head", "options"]
    filterset_fields = ["status", "category"]
    search_fields = ["ticket_no", "name", "email", "mobile", "registration_no", "subject"]

    def perform_update(self, serializer):
        before = serializer.instance.admin_reply
        ticket = serializer.save()
        if ticket.admin_reply and ticket.admin_reply != before:
            ticket.replied_at = timezone.now()
            ticket.save(update_fields=["replied_at", "updated_at"])
            emails.send_support_reply(ticket)
        log_action(self.request, "stre_support_updated", ticket, {"status": ticket.status})

    @action(detail=False, methods=["get"])
    def counts(self, request):
        data = dict(StreSupportTicket.objects.values_list("status").annotate(n=Count("id")).values_list("status", "n"))
        return Response({"open": data.get("open", 0), "in_progress": data.get("in_progress", 0), "resolved": data.get("resolved", 0)})


class StreNoticeAdminViewSet(viewsets.ModelViewSet):
    queryset = StreNotice.objects.all()
    serializer_class = StreNoticeSerializer
    permission_classes = [IsAuthenticated, IsStreAdmin]
    pagination_class = StrePagination
    search_fields = ["title", "body"]


def active_stre_notices():
    today = timezone.localdate()
    return StreNotice.objects.filter(is_active=True, publish_on__lte=today).filter(Q(expires_on__isnull=True) | Q(expires_on__gte=today))


class StrePublicNoticesView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AtomicScopedRateThrottle]
    throttle_scope = "stre_public_notices"

    def get(self, request):
        values = exam_values(current_exam() or StreExam.objects.order_by("-exam_date").first())
        data = StreNoticeSerializer(active_stre_notices()[:20], many=True).data
        for row in data:
            row["title"], row["body"] = fill(row["title"], values), fill(row["body"], values)
        return Response(data)


class StreNoticeFileView(APIView):
    """STRE notice ki PDF: active notice ho to koi bhi dekhe; STRE admin hamesha."""

    authentication_classes = [OptionalCookieJWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [AtomicScopedRateThrottle]
    throttle_scope = "public_media"

    def get(self, request, notice_id):
        notice = StreNotice.objects.filter(pk=notice_id).first()
        if notice is None or not notice.attachment:
            raise Http404
        is_admin = request.user.is_authenticated and request.user.role in ("stre_admin", "super_admin")
        if not is_admin and not active_stre_notices().filter(pk=notice.pk).exists():
            raise Http404
        try:
            handle = notice.attachment.open("rb")
        except FileNotFoundError as exc:
            raise Http404 from exc
        name = notice.attachment.name.rsplit("/", 1)[-1]
        response = FileResponse(handle, content_type="application/pdf", as_attachment=request.query_params.get("download") == "1", filename=name)
        response["Cache-Control"] = "private, max-age=300"
        return response



# ---------------------------------------------------------------- email OTP + captcha


class StreOtpSendView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreOtpSendThrottle]

    def post(self, request):
        from django.core.exceptions import ValidationError as DjangoValidationError
        from django.core.validators import validate_email

        email = str(request.data.get("email", "")).strip().lower()
        try:
            validate_email(email)
        except DjangoValidationError as exc:
            raise ValidationError({"email": "Enter a valid email address, e.g. name@example.com."}) from exc
        exam = current_exam()
        if exam and StreRegistration.objects.filter(exam=exam, email=email).exists():
            raise ValidationError({"email": "This email is already registered for this exam. Use 'Check status' to see your registration."})
        code = security.create_otp(email)
        if not emails.send_otp(email, code):
            raise ValidationError({"email": "Could not send the OTP email. Please check the address and try again."})
        return Response({"detail": f"OTP sent to {email}. It is valid for {security.OTP_VALID_MINUTES} minutes.", "resend_after": security.OTP_RESEND_SECONDS})


class StreOtpVerifyView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreOtpVerifyThrottle]

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        code = "".join(ch for ch in str(request.data.get("code", "")) if ch.isdigit())
        if len(code) != 6:
            raise ValidationError({"code": "Enter the 6-digit OTP from your email."})
        token = security.verify_otp(email, code)
        return Response({"email_token": token, "detail": "Email verified."})


class StreCaptchaView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AtomicScopedRateThrottle]
    throttle_scope = "stre_captcha"

    def get(self, request):
        captcha, svg = security.new_captcha()
        return Response({"id": str(captcha.pk), "svg": svg})

