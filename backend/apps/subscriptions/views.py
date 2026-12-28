import json
import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from decimal import Decimal, InvalidOperation
from django.utils import timezone
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.status import HTTP_200_OK, HTTP_201_CREATED, HTTP_202_ACCEPTED, HTTP_400_BAD_REQUEST, HTTP_403_FORBIDDEN, HTTP_502_BAD_GATEWAY
from rest_framework.views import APIView

from apps.accounts.authentication import OptionalCookieJWTAuthentication
from apps.core import phonepe
from apps.core.audit import log_action
from apps.core.roles import Role
from apps.core.validators import normalize_mobile
from apps.core.throttles import SubscriptionCatalogThrottle
from apps.accounts.models import User
from apps.schools.models import School

from .access import access_snapshot
from apps.stre.payments import cashfree_mode

from .payments import (
    checkout_provider, create_cashfree_subscription, create_phonepe_subscription, fetch_for_checkout, is_phonepe, webhook_is_valid,
)
from .plans import PLAN_CATALOG, public_catalog, term_end
from .models import SchoolSubscription, SubscriptionCheckout, SubscriptionStatus
from .serializers import CheckoutSerializer, PublicCheckoutSerializer

log = logging.getLogger(__name__)


def _start_provider_checkout(checkout, plan, customer, return_path):
    """PhonePe (pehle) ya Cashfree par subscription checkout. Returns the response body (without 201)."""
    site = settings.SITE_URL.rstrip("/")
    if checkout_provider() == "phonepe":
        subscription_id, redirect_url, payload = create_phonepe_subscription(
            checkout, plan, return_url=f"{site}{return_path}?subscription=return&subscription_id={{subscription_id}}",
        )
        checkout.cashfree_subscription_id = subscription_id
        checkout.provider_payload = payload
        checkout.save(update_fields=["cashfree_subscription_id", "provider_payload", "updated_at"])
        return {"provider": "phonepe", "checkout_id": str(checkout.pk), "subscription_id": subscription_id, "redirect_url": redirect_url, "plan": checkout.plan}
    subscription_id, session_id, payload = create_cashfree_subscription(checkout, plan, customer, return_url=f"{site}{return_path}?subscription=return")
    checkout.cashfree_subscription_id = subscription_id
    checkout.cashfree_session_id = session_id
    checkout.provider_payload = payload
    checkout.save(update_fields=["cashfree_subscription_id", "cashfree_session_id", "provider_payload", "updated_at"])
    return {"provider": "cashfree", "checkout_id": str(checkout.pk), "subscription_id": subscription_id, "subscription_session_id": session_id, "mode": cashfree_mode(), "plan": checkout.plan}


def _school_for(user, data):
    if user.role == Role.SUPER_ADMIN:
        return user.school or School.objects.filter(pk=data.get("school")).first()
    return user.school


class SubscriptionCatalogView(APIView):
    authentication_classes = [OptionalCookieJWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [SubscriptionCatalogThrottle]

    def get(self, request):
        return Response({"plans": public_catalog(), "currency": "INR", "grace_days": 3, "reminder_days": 7})


class SubscriptionUsageView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != Role.SUPER_ADMIN:
            return Response({"detail": "Super Admin access required."}, status=HTTP_403_FORBIDDEN)
        rows = []
        for school in School.objects.all().order_by("name"):
            snapshot = access_snapshot(school)
            rows.append({
                "school_id": str(school.pk), "school": school.name, "code": school.code,
                "plan": snapshot["plan"], "status": snapshot["status"],
                "expires_at": snapshot["expires_at"], "grace_until": snapshot["grace_until"],
                "active_users": school.users.filter(is_active=True).count(),
            })
        return Response({"schools": rows, "total_schools": len(rows), "active_schools": sum(row["status"] in {"active", "grace"} for row in rows)})


class SubscriptionMeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.school_id:
            return Response({"school": None, "subscription": None, "access": []})
        snapshot = access_snapshot(request.user.school)
        sub = snapshot["subscription"]
        return Response({
            "school": {"id": str(request.user.school_id), "name": request.user.school.name},
            "subscription": None if not sub else {
                "id": str(sub.pk), "plan": sub.plan, "status": snapshot["status"], "amount": str(sub.amount),
                "starts_at": sub.starts_at, "expires_at": sub.expires_at, "grace_until": sub.grace_until,
            },
            "legacy_plan": None if sub else snapshot["plan"],
            "access": sorted(PLAN_CATALOG[snapshot["plan"]]["modules"]),
        })


class SubscriptionCheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.role not in {Role.SCHOOL_ADMIN, Role.SUPER_ADMIN}:
            return Response({"detail": "Only a school administrator can purchase a plan."}, status=HTTP_403_FORBIDDEN)
        school = _school_for(request.user, request.data)
        if not school:
            return Response({"detail": "Select a school before starting checkout."}, status=HTTP_400_BAD_REQUEST)
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan_code = serializer.validated_data["plan"]
        plan = PLAN_CATALOG[plan_code]
        if not checkout_provider():
            return Response({"detail": "Online subscription checkout is not configured yet."}, status=HTTP_502_BAD_GATEWAY)
        try:
            phone = normalize_mobile(request.user.phone)
        except Exception:
            phone = ""
        if not phone:
            return Response({"detail": "Add a valid mobile number to your profile before paying."}, status=HTTP_400_BAD_REQUEST)
        checkout = SubscriptionCheckout.objects.create(school=school, requested_by=request.user, plan=plan_code, amount=plan["amount"])
        try:
            body = _start_provider_checkout(
                checkout, plan, {"name": request.user.get_full_name() or request.user.email, "email": request.user.email, "phone": phone}, "/subscription",
            )
        except Exception as exc:
            checkout.status = SubscriptionStatus.FAILED
            checkout.provider_payload = {"error": str(exc)[:250]}
            checkout.save(update_fields=["status", "provider_payload", "updated_at"])
            return Response({"detail": "Could not start payment checkout. Please try again."}, status=HTTP_502_BAD_GATEWAY)
        log_action(request, "subscription_checkout_created", checkout, {"plan": plan_code, "amount": str(plan["amount"]), "provider": body["provider"]})
        return Response(body, status=HTTP_201_CREATED)


class PublicSubscriptionCheckoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = PublicCheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if not checkout_provider():
            return Response({"detail": "Online subscription checkout is not configured yet."}, status=HTTP_502_BAD_GATEWAY)
        if School.objects.filter(code__iexact=data["school_code"]).exists():
            return Response({"school_code": "This school code is already in use."}, status=HTTP_400_BAD_REQUEST)
        if User.objects.filter(email__iexact=data["email"]).exists():
            return Response({"email": "This email already has an account. Please sign in and purchase from Plans & Billing."}, status=HTTP_400_BAD_REQUEST)
        try:
            phone = normalize_mobile(data["phone"])
            validate_password(data["password"])
        except Exception as exc:
            return Response({"detail": str(exc)}, status=HTTP_400_BAD_REQUEST)
        plan_code = data["plan"]
        plan = PLAN_CATALOG[plan_code]
        try:
            with transaction.atomic():
                school = School.objects.create(name=data["school_name"].strip(), code=data["school_code"].upper(), email=data["email"], phone=phone, is_active=False)
                first, *last = data["admin_name"].strip().split()
                admin = User(email=data["email"].lower(), first_name=first, last_name=" ".join(last), phone=phone, role=Role.SCHOOL_ADMIN, school=school, is_active=False)
                admin.set_password(data["password"])
                admin.save()
                checkout = SubscriptionCheckout.objects.create(school=school, plan=plan_code, amount=plan["amount"])
                body = _start_provider_checkout(checkout, plan, {"name": data["admin_name"], "email": data["email"], "phone": phone}, "/plans")
        except Exception:
            return Response({"detail": "Could not start payment checkout. Please try again."}, status=HTTP_502_BAD_GATEWAY)
        return Response(body, status=HTTP_201_CREATED)


class SubscriptionReturnView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = [OptionalCookieJWTAuthentication]

    def get(self, request):
        subscription_id = request.query_params.get("subscription_id") or request.query_params.get("subscriptionId")
        if not subscription_id:
            return Response({"status": "pending"}, status=HTTP_202_ACCEPTED)
        checkout = SubscriptionCheckout.objects.filter(cashfree_subscription_id=subscription_id).first()
        if not checkout:
            return Response({"status": "pending"}, status=HTTP_202_ACCEPTED)
        try:
            data = fetch_for_checkout(checkout)
        except Exception:
            return Response({"status": "pending", "checkout_id": str(checkout.pk)}, status=HTTP_202_ACCEPTED)
        _activate_from_provider(checkout, data)
        checkout.refresh_from_db(fields=["status"])
        return Response({"status": checkout.status, "checkout_id": str(checkout.pk)})


def _activate_from_provider(checkout, data):
    # PhonePe: ek checkout sirf ek baar activate hota hai; renewals tasks.renew_phonepe_subscriptions karta hai.
    # (Cashfree me har renewal webhook yahi function dobara chalata tha.)
    if (
        is_phonepe(checkout.cashfree_subscription_id) and checkout.status == SubscriptionStatus.ACTIVE
        and str((data or {}).get("subscription_status") or "").upper() == "ACTIVE"
    ):
        return SchoolSubscription.objects.filter(cashfree_subscription_id=checkout.cashfree_subscription_id).first()
    plan_details = data.get("plan_details") if isinstance(data, dict) else {}
    try:
        provider_amount = Decimal(str((plan_details or {}).get("plan_amount")))
    except (InvalidOperation, TypeError):
        provider_amount = None
    if provider_amount is not None and provider_amount != checkout.amount:
        SubscriptionCheckout.objects.filter(pk=checkout.pk).update(status=SubscriptionStatus.FAILED, provider_payload={**(checkout.provider_payload or {}), "error": "Provider amount mismatch", "provider": data}, updated_at=timezone.now())
        return
    auth = data.get("authorization_details") if isinstance(data, dict) else {}
    status = str((auth or {}).get("authorization_status") or data.get("subscription_status") or data.get("status") or "").upper()
    if status not in {"ACTIVE", "SUCCESS", "PAID"}:
        if status in {"FAILED", "FAILURE", "CANCELLED", "REVOKED", "REFUNDED", "EXPIRED", "PAUSED"}:
            next_status = SubscriptionStatus.CANCELLED if status in {"CANCELLED", "REVOKED", "REFUNDED", "EXPIRED", "PAUSED"} else SubscriptionStatus.FAILED
            now = timezone.now()
            with transaction.atomic():
                SubscriptionCheckout.objects.filter(pk=checkout.pk).update(status=next_status, provider_payload=data, updated_at=now)
                if next_status == SubscriptionStatus.CANCELLED:
                    SchoolSubscription.objects.filter(
                        school=checkout.school,
                        cashfree_subscription_id=checkout.cashfree_subscription_id,
                        status__in=[SubscriptionStatus.ACTIVE, SubscriptionStatus.GRACE],
                    ).update(status=SubscriptionStatus.CANCELLED, provider_payload=data, updated_at=now)
                    # A refunded/revoked subscription must not leave the tenant active.
                    School.objects.filter(pk=checkout.school_id).update(is_active=False)
                    User.objects.filter(school_id=checkout.school_id, role=Role.SCHOOL_ADMIN).update(is_active=False)
        return
    now = timezone.now()
    expires = term_end(now, checkout.plan)
    with transaction.atomic():
        replaced = list(SchoolSubscription.objects.filter(school=checkout.school, status__in=[SubscriptionStatus.ACTIVE, SubscriptionStatus.GRACE]).exclude(
            cashfree_subscription_id=checkout.cashfree_subscription_id).values_list("cashfree_subscription_id", flat=True))
        SchoolSubscription.objects.filter(school=checkout.school, status__in=[SubscriptionStatus.ACTIVE, SubscriptionStatus.GRACE]).update(status=SubscriptionStatus.CANCELLED, updated_at=now)
        sub, _ = SchoolSubscription.objects.update_or_create(
            cashfree_subscription_id=checkout.cashfree_subscription_id,
            defaults={"school": checkout.school, "plan": checkout.plan, "status": SubscriptionStatus.ACTIVE, "amount": checkout.amount, "currency": "INR", "starts_at": now, "expires_at": expires, "grace_until": expires + timedelta(days=3), "provider_payload": data,
                      "last_payment_id": str((data or {}).get("payment_id") or "")[:100]},
        )
        checkout.status = SubscriptionStatus.ACTIVE
        checkout.completed_at = now
        checkout.provider_payload = data
        checkout.save(update_fields=["status", "completed_at", "provider_payload", "updated_at"])
        School.objects.filter(pk=checkout.school_id).update(is_active=True)
        User.objects.filter(school_id=checkout.school_id, role=Role.SCHOOL_ADMIN).update(is_active=True)
    # Naya plan aa gaya: purana PhonePe mandate band karo taaki dobara auto-debit na ho.
    for old_id in replaced:
        if is_phonepe(old_id):
            try:
                phonepe.cancel_subscription(old_id)
            except phonepe.PhonePeError:
                log.warning("Could not cancel replaced PhonePe mandate %s", old_id)
    return sub


class SubscriptionWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        raw = request.body
        if not webhook_is_valid(raw, request.headers.get("x-webhook-timestamp", ""), request.headers.get("x-webhook-signature", "")):
            return Response({"detail": "Invalid webhook signature."}, status=HTTP_400_BAD_REQUEST)
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            return Response({"detail": "Invalid webhook payload."}, status=HTTP_400_BAD_REQUEST)
        body = data.get("data") if isinstance(data, dict) else {}
        subscription_id = str((body or {}).get("subscription_id") or (body or {}).get("subscriptionId") or data.get("subscription_id") or "")
        checkout = SubscriptionCheckout.objects.filter(cashfree_subscription_id=subscription_id).first()
        if checkout and subscription_id:
            try:
                provider_data = fetch_for_checkout(checkout)
            except Exception:
                provider_data = data
            _activate_from_provider(checkout, provider_data)
        return Response({"received": True}, status=HTTP_200_OK)


def handle_phonepe_event(event, payload):
    """PhonePe webhook (STRE wala common endpoint yahan bhejta hai) ka subscription hissa.
    Payload par bharosa nahi: PhonePe status API se dobara poochha jata hai."""
    payload = payload if isinstance(payload, dict) else {}
    subscription_id = str(payload.get("merchantSubscriptionId") or ((payload.get("paymentFlow") or {}).get("merchantSubscriptionId")) or "")
    order_id = str(payload.get("merchantOrderId") or "")
    checkout = None
    if is_phonepe(subscription_id):
        checkout = SubscriptionCheckout.objects.filter(cashfree_subscription_id=subscription_id).first()
    elif order_id.startswith("OSHPPS_"):
        checkout = SubscriptionCheckout.objects.filter(provider_payload__setup_order_id=order_id).first()
    if checkout is not None:
        try:
            _activate_from_provider(checkout, fetch_for_checkout(checkout))
        except Exception:  # noqa: BLE001 — webhook ko 2xx dena hai; agla poll / return page sambhal lega
            log.exception("PhonePe subscription event %s for %s failed", event, checkout.pk)
    if order_id.startswith("OSHPPR_") or str(event).startswith("subscription.redemption"):
        from .tasks import renew_phonepe_subscriptions

        try:
            renew_phonepe_subscriptions()
        except Exception:  # noqa: BLE001
            log.exception("PhonePe renewal check after webhook failed")
