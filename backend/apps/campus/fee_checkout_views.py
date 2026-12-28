import json
import logging
import re

from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import phonepe
from apps.core.roles import Role
from apps.stre.payments import PaymentError, verify_cashfree_webhook

from .fee_checkout import PaymentUnavailable, checkout_status, merchant_account, reserve_checkout
from .models import FeeCheckout, FeeInvoice

logger = logging.getLogger(__name__)


def parent_invoices(queryset, user, *, prefix=""):
    return queryset.filter(**{
        f"{prefix}school_id": user.school_id,
        f"{prefix}student__is_active": True,
        f"{prefix}student__user__is_active": True,
        f"{prefix}student__parent_links__parent": user,
        f"{prefix}student__parent_links__school_id": user.school_id,
        f"{prefix}student__parent_links__is_active": True,
    })


def payment_status(checkout, account, request, *, start=False):
    try:
        return checkout_status(checkout, account, request, start=start)
    except PaymentError as error:
        logger.warning("School fee checkout %s verification failed (%s)", checkout.pk, error.status or "payment data")
        raise PaymentUnavailable() from error


class StartFeeCheckoutView(APIView):
    def post(self, request, invoice_id):
        if request.user.role != Role.PARENT:
            raise PermissionDenied("A linked parent account is required to pay online.")
        invoice = get_object_or_404(parent_invoices(FeeInvoice.objects.all(), request.user), pk=invoice_id)
        account = merchant_account(invoice.school_id)
        if account is None:
            raise ValidationError("Online payments are unavailable for this school.")
        checkout = reserve_checkout(invoice.pk, request.user, account)
        result = payment_status(checkout, account, request, start=True)
        if result["status"] == "expired":
            checkout = reserve_checkout(invoice.pk, request.user, account)
            result = payment_status(checkout, account, request, start=True)
        return Response(result)


class VerifyFeeCheckoutView(APIView):
    def post(self, request, checkout_id):
        checkouts = FeeCheckout.objects.select_related("invoice")
        if request.user.role == Role.PARENT:
            checkouts = parent_invoices(checkouts, request.user, prefix="invoice__")
        elif request.user.role in (Role.SCHOOL_ADMIN, Role.ACCOUNTANT):
            checkouts = checkouts.filter(invoice__school_id=request.user.school_id)
        elif request.user.role != Role.SUPER_ADMIN:
            raise PermissionDenied()
        checkout = get_object_or_404(checkouts, pk=checkout_id)
        account = merchant_account(checkout.invoice.school_id)
        if account is None and not checkout.payment_id:
            raise PaymentUnavailable()
        return Response(payment_status(checkout, account, request))


class FeeCashfreeWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request):
        raw_body = request.body
        try:
            payload = json.loads(raw_body)
            if payload.get("type") != "PAYMENT_SUCCESS_WEBHOOK":
                return Response({"detail": "Ignored."})
            order_id = payload["data"]["order"]["order_id"]
            if not isinstance(order_id, str) or not re.fullmatch(r"fee_[0-9a-f]{32}", order_id):
                return Response({"detail": "Ignored."})
        except (AttributeError, KeyError, TypeError, ValueError):
            raise ValidationError("Invalid webhook body.") from None
        checkout = FeeCheckout.objects.select_related("invoice").filter(pk=order_id[4:]).first()
        if checkout is None:
            return Response({"detail": "Ignored."})
        account = merchant_account(checkout.invoice.school_id)
        if account is None:
            raise PaymentUnavailable()
        timestamp = request.headers.get("x-webhook-timestamp")
        signature = request.headers.get("x-webhook-signature")
        if not timestamp or not signature or not verify_cashfree_webhook(raw_body, timestamp, signature, secret_key=account["secret_key"]):
            raise PermissionDenied("Invalid webhook signature.")
        result = payment_status(checkout, account, request)
        if result["status"] != "paid":
            raise PaymentUnavailable()
        return Response({"detail": "Payment verified."})


class FeePhonePeWebhookView(APIView):
    """School ke apne PhonePe merchant ka webhook. Authorization = SHA256(username:password) us school ke
    account ka; payload par bharosa nahi, order status API se confirm."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request):
        try:
            payload = json.loads(request.body)
            order_id = (payload.get("payload") or {}).get("merchantOrderId")
            if not isinstance(order_id, str) or not re.fullmatch(r"fee_[0-9a-f]{32}", order_id):
                return Response({"detail": "Ignored."})
        except (AttributeError, TypeError, ValueError):
            raise ValidationError("Invalid webhook body.") from None
        checkout = FeeCheckout.objects.select_related("invoice").filter(pk=order_id[4:]).first()
        if checkout is None:
            return Response({"detail": "Ignored."})
        account = merchant_account(checkout.invoice.school_id)
        if account is None or account.get("provider") != "phonepe":
            raise PaymentUnavailable()
        if not phonepe.verify_webhook(request.headers.get("Authorization", ""), account=account):
            raise PermissionDenied("Invalid webhook signature.")
        result = payment_status(checkout, account, request)
        return Response({"detail": "Payment verified." if result["status"] == "paid" else "Recorded."})
