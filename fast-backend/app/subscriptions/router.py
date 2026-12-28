"""Port of backend/apps/subscriptions/views.py — plan catalog, checkout
(logged-in admin + public self-signup), Cashfree return/webhook activation,
and usage/me snapshots. Module-path plan-gating (subscription_allows /
SubscriptionAccessPermission) is ported as app/subscriptions/middleware.py's
SubscriptionAccessMiddleware, wired into app/main.py — see that module."""
import json
import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.config import get_settings
from app.core import phonepe
from app.core.audit import log_action
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.roles import Role
from app.core.security.password_validation import validate_password_strength
from app.core.security.passwords import hash_password
from app.core.security.rate_limit import shared_ip_rate_limit
from app.core.validators import normalize_mobile
from app.schools.models import School
from app.subscriptions.access import access_snapshot
from app.subscriptions.models import SchoolSubscription, SubscriptionCheckout, SubscriptionStatus
from app.subscriptions.payments import (
    PaymentError,
    cashfree_mode,
    checkout_provider,
    create_cashfree_subscription,
    create_phonepe_subscription,
    fetch_for_checkout,
    is_phonepe,
    webhook_is_valid,
)
from app.subscriptions.plans import PLAN_CATALOG, public_catalog, term_end
from app.subscriptions.schemas import CatalogOut, CheckoutIn, CheckoutOut, PublicCheckoutIn

router = APIRouter(tags=["subscriptions"])
log = logging.getLogger(__name__)


async def _start_provider_checkout(checkout: SubscriptionCheckout, plan: dict, customer: dict, return_path: str) -> CheckoutOut:
    """PhonePe (pehle) ya Cashfree par subscription checkout (Django _start_provider_checkout jaisa)."""
    site = get_settings().site_url.rstrip("/")
    if checkout_provider() == "phonepe":
        subscription_id, redirect_url, payload = await create_phonepe_subscription(
            checkout, plan, return_url=f"{site}{return_path}?subscription=return&subscription_id={{subscription_id}}")
        checkout.cashfree_subscription_id = subscription_id
        checkout.provider_payload = payload
        return CheckoutOut(provider="phonepe", checkout_id=str(checkout.id), subscription_id=subscription_id, redirect_url=redirect_url, plan=checkout.plan)
    subscription_id, session_id, payload = await create_cashfree_subscription(checkout, plan, customer, return_url=f"{site}{return_path}?subscription=return")
    checkout.cashfree_subscription_id = subscription_id
    checkout.cashfree_session_id = session_id
    checkout.provider_payload = payload
    return CheckoutOut(provider="cashfree", checkout_id=str(checkout.id), subscription_id=subscription_id, subscription_session_id=session_id, mode=cashfree_mode(), plan=checkout.plan)


async def _school_for(db: AsyncSession, current: AuthenticatedUser, school_id) -> School | None:
    if current.user.school_id:
        return (await db.execute(select(School).where(School.id == current.user.school_id))).scalar_one_or_none()
    if current.user.role == Role.SUPER_ADMIN.value and school_id:
        return (await db.execute(select(School).where(School.id == school_id))).scalar_one_or_none()
    return None


@router.get("/subscriptions/catalog/", response_model=CatalogOut, dependencies=[Depends(shared_ip_rate_limit(scope="subscription_catalog", limit=120, window_seconds=60))])
async def subscription_catalog():
    return CatalogOut(plans=public_catalog())


@router.get("/subscriptions/usage/")
async def subscription_usage(current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    if current.user.role != Role.SUPER_ADMIN.value:
        raise ApiError(status.HTTP_403_FORBIDDEN, "Super Admin access required.")
    schools = (await db.execute(select(School).order_by(School.name))).scalars().all()
    rows = []
    for school in schools:
        snapshot = await access_snapshot(db, school)
        active_users = await db.scalar(select(func.count()).select_from(User).where(User.school_id == school.id, User.is_active.is_(True)))
        rows.append({
            "school_id": str(school.id), "school": school.name, "code": school.code,
            "plan": snapshot["plan"], "status": snapshot["status"],
            "expires_at": snapshot["expires_at"], "grace_until": snapshot["grace_until"],
            "active_users": active_users,
        })
    return {"schools": rows, "total_schools": len(rows), "active_schools": sum(1 for row in rows if row["status"] in ("active", "grace"))}


@router.get("/subscriptions/me/")
async def subscription_me(current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    if not current.user.school_id:
        return {"school": None, "subscription": None, "access": []}
    school = (await db.execute(select(School).where(School.id == current.user.school_id))).scalar_one()
    snapshot = await access_snapshot(db, school)
    sub = snapshot["subscription"]
    return {
        "school": {"id": str(school.id), "name": school.name},
        "subscription": None if not sub else {
            "id": str(sub.id), "plan": sub.plan, "status": snapshot["status"], "amount": str(sub.amount),
            "starts_at": sub.starts_at, "expires_at": sub.expires_at, "grace_until": sub.grace_until,
        },
        "legacy_plan": None if sub else snapshot["plan"],
        "access": sorted(PLAN_CATALOG[snapshot["plan"]]["modules"]),
    }


@router.post("/subscriptions/checkout/", response_model=CheckoutOut, status_code=status.HTTP_201_CREATED)
async def subscription_checkout(
    request: Request, body: CheckoutIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    if current.user.role not in (Role.SCHOOL_ADMIN.value, Role.SUPER_ADMIN.value):
        raise ApiError(status.HTTP_403_FORBIDDEN, "Only a school administrator can purchase a plan.")
    school = await _school_for(db, current, body.school)
    if not school:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Select a school before starting checkout.")
    plan = PLAN_CATALOG[body.plan]
    if not checkout_provider():
        raise ApiError(status.HTTP_502_BAD_GATEWAY, "Online subscription checkout is not configured yet.")
    try:
        phone = normalize_mobile(current.user.phone)
    except Exception:
        phone = ""
    if not phone:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Add a valid mobile number to your profile before paying.")

    checkout = SubscriptionCheckout(school_id=school.id, requested_by_id=current.user.id, plan=body.plan, amount=plan["amount"])
    db.add(checkout)
    await db.flush()

    full_name = f"{current.user.first_name} {current.user.last_name}".strip() or current.user.email
    try:
        out = await _start_provider_checkout(checkout, plan, {"name": full_name, "email": current.user.email, "phone": phone}, "/subscription")
    except Exception as exc:
        checkout.status = SubscriptionStatus.FAILED
        checkout.provider_payload = {"error": str(exc)[:250]}
        await db.commit()
        raise ApiError(status.HTTP_502_BAD_GATEWAY, "Could not start payment checkout. Please try again.") from exc

    await log_action(db, request, "subscription_checkout_created", user_id=current.user.id, model_name="SubscriptionCheckout", object_id=checkout.id, school_id=school.id, changes={"plan": body.plan, "amount": str(plan["amount"]), "provider": out.provider})
    return out


@router.post("/subscriptions/public-checkout/", response_model=CheckoutOut, status_code=status.HTTP_201_CREATED)
async def public_subscription_checkout(body: PublicCheckoutIn, db: AsyncSession = Depends(get_db_session)):
    if not checkout_provider():
        raise ApiError(status.HTTP_502_BAD_GATEWAY, "Online subscription checkout is not configured yet.")
    if (await db.execute(select(School.id).where(func.lower(School.code) == body.school_code.lower()))).scalar_one_or_none():
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"school_code": "This school code is already in use."})
    if (await db.execute(select(User.id).where(func.lower(User.email) == body.email.lower()))).scalar_one_or_none():
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": "This email already has an account. Please sign in and purchase from Plans & Billing."})
    try:
        phone = normalize_mobile(body.phone)
    except Exception as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    password_errors = validate_password_strength(body.password)
    if password_errors:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"password": password_errors})

    plan = PLAN_CATALOG[body.plan]
    now = datetime.now(timezone.utc)
    first, *last = body.admin_name.strip().split()

    # Django wraps school+admin+checkout+gateway-call in one transaction.atomic()
    # and treats ANY failure in that block the same way (rollback everything, 502) —
    # matched here with one try/except around the whole sequence rather than Django's
    # finer-grained db.flush() checkpoints, since asyncpg/SQLAlchemy surfaces a failed
    # flush as an exception at the same point Django's ORM would.
    try:
        school = School(
            name=body.school_name.strip(), code=body.school_code.upper(), email=body.email, phone=phone,
            address="", city="", state="", pincode="", plan="standard", is_active=False,
        )
        db.add(school)
        await db.flush()
        admin = User(
            email=body.email.lower(), first_name=first, last_name=" ".join(last), phone=phone,
            role=Role.SCHOOL_ADMIN.value, school_id=school.id, is_active=False,
            password=hash_password(body.password), date_joined=now,
        )
        db.add(admin)
        checkout = SubscriptionCheckout(school_id=school.id, plan=body.plan, amount=plan["amount"])
        db.add(checkout)
        await db.flush()

        out = await _start_provider_checkout(checkout, plan, {"name": body.admin_name, "email": body.email, "phone": phone}, "/plans")
        await db.commit()
    except Exception as exc:
        await db.rollback()
        raise ApiError(status.HTTP_502_BAD_GATEWAY, "Could not start payment checkout. Please try again.") from exc
    return out


async def _activate_from_provider(db: AsyncSession, checkout: SubscriptionCheckout, data: dict) -> None:
    # PhonePe: ek checkout sirf ek baar activate; renewals tasks.renew_phonepe_subscriptions karta hai.
    if is_phonepe(checkout.cashfree_subscription_id) and checkout.status == SubscriptionStatus.ACTIVE and str((data or {}).get("subscription_status") or "").upper() == "ACTIVE":
        return
    plan_details = data.get("plan_details") if isinstance(data, dict) else {}
    try:
        provider_amount = Decimal(str((plan_details or {}).get("plan_amount")))
    except (InvalidOperation, TypeError):
        provider_amount = None
    if provider_amount is not None and provider_amount != checkout.amount:
        checkout.status = SubscriptionStatus.FAILED
        checkout.provider_payload = {**(checkout.provider_payload or {}), "error": "Provider amount mismatch", "provider": data}
        await db.commit()
        return

    auth = data.get("authorization_details") if isinstance(data, dict) else {}
    provider_status = str((auth or {}).get("authorization_status") or data.get("subscription_status") or data.get("status") or "").upper()
    now = datetime.now(timezone.utc)
    if provider_status not in ("ACTIVE", "SUCCESS", "PAID"):
        if provider_status in ("FAILED", "FAILURE", "CANCELLED", "REVOKED", "REFUNDED", "EXPIRED", "PAUSED"):
            next_status = SubscriptionStatus.CANCELLED if provider_status in ("CANCELLED", "REVOKED", "REFUNDED", "EXPIRED", "PAUSED") else SubscriptionStatus.FAILED
            checkout.status = next_status
            checkout.provider_payload = data
            if next_status == SubscriptionStatus.CANCELLED:
                active_subs = (await db.execute(
                    select(SchoolSubscription).where(
                        SchoolSubscription.school_id == checkout.school_id,
                        SchoolSubscription.cashfree_subscription_id == checkout.cashfree_subscription_id,
                        SchoolSubscription.status.in_((SubscriptionStatus.ACTIVE, SubscriptionStatus.GRACE)),
                    )
                )).scalars().all()
                for sub in active_subs:
                    sub.status = SubscriptionStatus.CANCELLED
                    sub.provider_payload = data
                # A refunded/revoked subscription must not leave the tenant active.
                school = (await db.execute(select(School).where(School.id == checkout.school_id))).scalar_one()
                school.is_active = False
                admins = (await db.execute(select(User).where(User.school_id == checkout.school_id, User.role == Role.SCHOOL_ADMIN.value))).scalars().all()
                for admin in admins:
                    admin.is_active = False
            await db.commit()
        return

    expires = term_end(now, checkout.plan)
    existing = (await db.execute(
        select(SchoolSubscription).where(SchoolSubscription.school_id == checkout.school_id, SchoolSubscription.status.in_((SubscriptionStatus.ACTIVE, SubscriptionStatus.GRACE)))
    )).scalars().all()
    replaced = [sub.cashfree_subscription_id for sub in existing if sub.cashfree_subscription_id != checkout.cashfree_subscription_id]
    for sub in existing:
        sub.status = SubscriptionStatus.CANCELLED

    sub = (await db.execute(select(SchoolSubscription).where(SchoolSubscription.cashfree_subscription_id == checkout.cashfree_subscription_id))).scalar_one_or_none()
    if sub is None:
        sub = SchoolSubscription(cashfree_subscription_id=checkout.cashfree_subscription_id)
        db.add(sub)
    sub.school_id = checkout.school_id
    sub.plan = checkout.plan
    sub.status = SubscriptionStatus.ACTIVE
    sub.amount = checkout.amount
    sub.currency = "INR"
    sub.starts_at = now
    sub.expires_at = expires
    sub.grace_until = expires + timedelta(days=3)
    sub.provider_payload = data
    sub.last_payment_id = str((data or {}).get("payment_id") or "")[:100]

    checkout.status = SubscriptionStatus.ACTIVE
    checkout.completed_at = now
    checkout.provider_payload = data

    school = (await db.execute(select(School).where(School.id == checkout.school_id))).scalar_one()
    school.is_active = True
    admins = (await db.execute(select(User).where(User.school_id == checkout.school_id, User.role == Role.SCHOOL_ADMIN.value))).scalars().all()
    for admin in admins:
        admin.is_active = True
    await db.commit()
    # Naya plan: purana PhonePe mandate band karo taaki dobara auto-debit na ho.
    for old_id in replaced:
        if is_phonepe(old_id):
            try:
                await phonepe.cancel_subscription(old_id)
            except phonepe.PhonePeError:
                log.warning("Could not cancel replaced PhonePe mandate %s", old_id)


@router.get("/subscriptions/return/")
async def subscription_return(subscription_id: str | None = None, subscriptionId: str | None = None, db: AsyncSession = Depends(get_db_session)):
    sub_id = subscription_id or subscriptionId
    if not sub_id:
        return JSONResponse({"status": "pending"}, status_code=status.HTTP_202_ACCEPTED)
    checkout = (await db.execute(select(SubscriptionCheckout).where(SubscriptionCheckout.cashfree_subscription_id == sub_id))).scalar_one_or_none()
    if not checkout:
        return JSONResponse({"status": "pending"}, status_code=status.HTTP_202_ACCEPTED)
    try:
        data = await fetch_for_checkout(checkout)
    except Exception:
        return JSONResponse({"status": "pending", "checkout_id": str(checkout.id)}, status_code=status.HTTP_202_ACCEPTED)
    await _activate_from_provider(db, checkout, data)
    return {"status": checkout.status, "checkout_id": str(checkout.id)}


@router.post("/subscriptions/cashfree-webhook/")
async def subscription_cashfree_webhook(request: Request, db: AsyncSession = Depends(get_db_session)):
    raw = await request.body()
    if not webhook_is_valid(raw, request.headers.get("x-webhook-timestamp", ""), request.headers.get("x-webhook-signature", "")):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Invalid webhook signature.")
    try:
        data = json.loads(raw or b"{}")
    except ValueError:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Invalid webhook payload.") from None
    body = data.get("data") if isinstance(data, dict) else {}
    subscription_id = str((body or {}).get("subscription_id") or (body or {}).get("subscriptionId") or data.get("subscription_id") or "")
    checkout = None
    if subscription_id:
        checkout = (await db.execute(select(SubscriptionCheckout).where(SubscriptionCheckout.cashfree_subscription_id == subscription_id))).scalar_one_or_none()
    if checkout and subscription_id:
        try:
            provider_data = await fetch_for_checkout(checkout)
        except Exception:
            provider_data = data
        await _activate_from_provider(db, checkout, provider_data)
    return {"received": True}


async def handle_phonepe_event(db: AsyncSession, event: str, payload: dict) -> None:
    """PhonePe webhook (STRE wala common endpoint) ka subscription hissa; status API se dobara confirm."""
    payload = payload if isinstance(payload, dict) else {}
    subscription_id = str(payload.get("merchantSubscriptionId") or (payload.get("paymentFlow") or {}).get("merchantSubscriptionId") or "")
    order_id = str(payload.get("merchantOrderId") or "")
    checkout = None
    if is_phonepe(subscription_id):
        checkout = (await db.execute(select(SubscriptionCheckout).where(SubscriptionCheckout.cashfree_subscription_id == subscription_id))).scalar_one_or_none()
    elif order_id.startswith("OSHPPS_"):
        checkout = (await db.execute(select(SubscriptionCheckout).where(SubscriptionCheckout.provider_payload["setup_order_id"].astext == order_id))).scalar_one_or_none()
    if checkout is not None:
        try:
            await _activate_from_provider(db, checkout, await fetch_for_checkout(checkout))
        except Exception:  # noqa: BLE001 — webhook ko 2xx; return page / agla poll sambhal lega
            log.exception("PhonePe subscription event %s for %s failed", event, checkout.id)
    if order_id.startswith("OSHPPR_") or str(event).startswith("subscription.redemption"):
        from app.subscriptions.tasks import renew_phonepe_subscriptions

        try:
            await renew_phonepe_subscriptions(db)
        except Exception:  # noqa: BLE001
            log.exception("PhonePe renewal check after webhook failed")
