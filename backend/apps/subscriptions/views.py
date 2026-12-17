import json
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
from apps.core.audit import log_action
from apps.core.roles import Role
from apps.core.validators import normalize_mobile
from apps.core.throttles import SubscriptionCatalogThrottle
from apps.accounts.models import User
from apps.schools.models import School

from .access import access_snapshot
from .payments import create_cashfree_subscription, fetch_subscription, subscription_enabled, webhook_is_valid
from .plans import PLAN_CATALOG, public_catalog, term_end
from .models import SchoolSubscription, SubscriptionCheckout, SubscriptionStatus
from .serializers import CheckoutSerializer, PublicCheckoutSerializer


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
        if not subscription_enabled():
            return Response({"detail": "Cashfree subscription checkout is not configured yet."}, status=HTTP_502_BAD_GATEWAY)
        try:
            phone = normalize_mobile(request.user.phone)
        except Exception:
            phone = ""
        if not phone:
            return Response({"detail": "Add a valid mobile number to your profile before paying."}, status=HTTP_400_BAD_REQUEST)
        checkout = SubscriptionCheckout.objects.create(school=school, requested_by=request.user, plan=plan_code, amount=plan["amount"])
        return_url = f"{settings.SITE_URL.rstrip('/')}/dashboard?subscription=return"
        try:
            subscription_id, session_id, payload = create_cashfree_subscription(
                checkout, plan, {"name": request.user.get_full_name() or request.user.email, "email": request.user.email, "phone": phone}, return_url=return_url,
            )
        except Exception as exc:
            checkout.status = SubscriptionStatus.FAILED
            checkout.provider_payload = {"error": str(exc)[:250]}
            checkout.save(update_fields=["status", "provider_payload", "updated_at"])
            return Response({"detail": "Could not start payment checkout. Please try again."}, status=HTTP_502_BAD_GATEWAY)
        checkout.cashfree_subscription_id = subscription_id
        checkout.cashfree_session_id = session_id
        checkout.provider_payload = payload
        checkout.save(update_fields=["cashfree_subscription_id", "cashfree_session_id", "provider_payload", "updated_at"])
        log_action(request, "subscription_checkout_created", checkout, {"plan": plan_code, "amount": str(plan["amount"])})
        return Response({"checkout_id": str(checkout.pk), "subscription_id": subscription_id, "subscription_session_id": session_id, "mode": cashfree_mode(), "plan": plan_code}, status=HTTP_201_CREATED)


class PublicSubscriptionCheckoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = PublicCheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if not subscription_enabled():
            return Response({"detail": "Cashfree subscription checkout is not configured yet."}, status=HTTP_502_BAD_GATEWAY)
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
                subscription_id, session_id, payload = create_cashfree_subscription(
                    checkout, plan, {"name": data["admin_name"], "email": data["email"], "phone": phone}, return_url=f"{settings.SITE_URL.rstrip('/')}/plans?subscription=return",
                )
                checkout.cashfree_subscription_id = subscription_id
                checkout.cashfree_session_id = session_id
                checkout.provider_payload = payload
                checkout.save(update_fields=["cashfree_subscription_id", "cashfree_session_id", "provider_payload", "updated_at"])
        except Exception:
            return Response({"detail": "Could not start payment checkout. Please try again."}, status=HTTP_502_BAD_GATEWAY)
        return Response({"checkout_id": str(checkout.pk), "subscription_id": subscription_id, "subscription_session_id": session_id, "mode": cashfree_mode(), "plan": plan_code}, status=HTTP_201_CREATED)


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
            data = fetch_subscription(subscription_id)
        except Exception:
            return Response({"status": "pending", "checkout_id": str(checkout.pk)}, status=HTTP_202_ACCEPTED)
        _activate_from_provider(checkout, data)
        return Response({"status": checkout.status, "checkout_id": str(checkout.pk)})


def _activate_from_provider(checkout, data):
    plan_details = data.get("plan_details") if isinstance(data, dict) else {}
    try:
        provider_amount = Decimal(str((plan_details or {}).get("plan_amount")))
    except (InvalidOperation, TypeError):
        provider_amount = None
    if provider_amount is not None and provider_amount != checkout.amount:
        SubscriptionCheckout.objects.filter(pk=checkout.pk).update(status=SubscriptionStatus.FAILED, provider_payload={"error": "Cashfree amount mismatch", "provider": data}, updated_at=timezone.now())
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
        SchoolSubscription.objects.filter(school=checkout.school, status__in=[SubscriptionStatus.ACTIVE, SubscriptionStatus.GRACE]).update(status=SubscriptionStatus.CANCELLED, updated_at=now)
        sub, _ = SchoolSubscription.objects.update_or_create(
            cashfree_subscription_id=checkout.cashfree_subscription_id,
            defaults={"school": checkout.school, "plan": checkout.plan, "status": SubscriptionStatus.ACTIVE, "amount": checkout.amount, "currency": "INR", "starts_at": now, "expires_at": expires, "grace_until": expires + timedelta(days=3), "provider_payload": data},
        )
        checkout.status = SubscriptionStatus.ACTIVE
        checkout.completed_at = now
        checkout.provider_payload = data
        checkout.save(update_fields=["status", "completed_at", "provider_payload", "updated_at"])
        School.objects.filter(pk=checkout.school_id).update(is_active=True)
        User.objects.filter(school_id=checkout.school_id, role=Role.SCHOOL_ADMIN).update(is_active=True)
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
                provider_data = fetch_subscription(subscription_id)
            except Exception:
                provider_data = data
            _activate_from_provider(checkout, provider_data)
        return Response({"received": True}, status=HTTP_200_OK)
