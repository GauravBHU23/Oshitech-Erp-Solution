"""Port of apps/campus/fee_checkout_views.py (StartFeeCheckoutView/
VerifyFeeCheckoutView/FeeCashfreeWebhookView) plus the record-adjustment/
collection/collection-csv/pending-csv actions apps/campus/views.py's
FeePaymentViewSet/FeeInvoiceViewSet expose."""
import json
import logging
import re
import uuid
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.campus.fee_adjustments import record_adjustment, verify_cashfree_refund
from app.campus.fee_checkout import checkout_status, merchant_account, reserve_checkout
from app.campus.fee_collection import export_collection
from app.campus.fees_router import FEE_READERS, _invoice_base_stmt, _invoice_out, _invoices_out_bulk, _payment_base_stmt
from app.campus.models import FeeAdjustment, FeeCheckout, FeeInvoice, FeePayment
from app.campus.payments import PaymentError, verify_cashfree_webhook
from app.campus.schemas import (
    CashfreeRefundIn,
    CollectionDatesIn,
    FeeCheckoutStatusOut,
    OfflineAdjustmentIn,
    RecordAdjustmentOut,
)
from app.core.crud_base import check_roles
from app.core.csv_export import csv_download
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.roles import ADMIN_ONLY, FEE_STAFF, Role
from app.schools.models import School
from app.students.models import ParentStudentLink, Student

logger = logging.getLogger(__name__)

checkout_router = APIRouter(tags=["fee-checkout"])


async def _payment_status(db: AsyncSession, checkout: FeeCheckout, account: dict, request, *, start: bool = False) -> dict:
    try:
        return await checkout_status(db, checkout, account, request, start=start)
    except PaymentError as error:
        logger.warning("School fee checkout %s verification failed (%s)", checkout.id, error.status or "payment data")
        raise ApiError(status.HTTP_502_BAD_GATEWAY, "Could not verify with the payment provider. Please check the payment status again shortly.") from error


@checkout_router.post("/fee-invoices/{invoice_id}/checkout/", response_model=FeeCheckoutStatusOut)
async def start_fee_checkout(
    request: Request,
    invoice_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    if current.user.role != Role.PARENT.value:
        raise ApiError(status.HTTP_403_FORBIDDEN, "A linked parent account is required to pay online.")
    linked_ids = (await db.execute(
        select(ParentStudentLink.student_id).where(
            ParentStudentLink.parent_id == current.user.id, ParentStudentLink.school_id == current.user.school_id,
            ParentStudentLink.is_active.is_(True),
        )
    )).scalars().all()
    active_ids = (await db.execute(
        select(Student.id).join(User, User.id == Student.user_id).where(
            Student.id.in_(linked_ids), Student.is_active.is_(True), User.is_active.is_(True),
        )
    )).scalars().all()
    invoice = (await db.execute(select(FeeInvoice).where(FeeInvoice.id == invoice_id, FeeInvoice.school_id == current.user.school_id, FeeInvoice.student_id.in_(active_ids)))).scalar_one_or_none()
    if invoice is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    account = merchant_account(invoice.school_id)
    if account is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Online payments are unavailable for this school.")

    checkout = await reserve_checkout(db, invoice.id, current.user, account)
    result = await _payment_status(db, checkout, account, request, start=True)
    if result["status"] == "expired":
        checkout = await reserve_checkout(db, invoice.id, current.user, account)
        result = await _payment_status(db, checkout, account, request, start=True)
    await db.commit()
    return result


@checkout_router.post("/fee-checkouts/{checkout_id}/verify/", response_model=FeeCheckoutStatusOut)
async def verify_fee_checkout(
    request: Request,
    checkout_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = select(FeeCheckout, FeeInvoice).join(FeeInvoice, FeeInvoice.id == FeeCheckout.invoice_id).where(FeeCheckout.id == checkout_id)
    if current.user.role == Role.PARENT.value:
        linked_ids = (await db.execute(
            select(ParentStudentLink.student_id).where(
                ParentStudentLink.parent_id == current.user.id, ParentStudentLink.school_id == current.user.school_id,
                ParentStudentLink.is_active.is_(True),
            )
        )).scalars().all()
        active_ids = (await db.execute(
            select(Student.id).join(User, User.id == Student.user_id).where(
                Student.id.in_(linked_ids), Student.is_active.is_(True), User.is_active.is_(True),
            )
        )).scalars().all()
        stmt = stmt.where(FeeInvoice.student_id.in_(active_ids))
    elif current.user.role in (Role.SCHOOL_ADMIN.value, Role.ACCOUNTANT.value):
        stmt = stmt.where(FeeInvoice.school_id == current.user.school_id)
    elif current.user.role != Role.SUPER_ADMIN.value:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action.")

    row = (await db.execute(stmt)).first()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    checkout, invoice = row
    account = merchant_account(invoice.school_id)
    if account is None and not checkout.payment_id:
        raise ApiError(status.HTTP_502_BAD_GATEWAY, "Could not verify with the payment provider. Please check the payment status again shortly.")
    result = await _payment_status(db, checkout, account, request)
    await db.commit()
    return result


@checkout_router.post("/fee-checkouts/cashfree-webhook/")
async def fee_cashfree_webhook(request: Request, db: AsyncSession = Depends(get_db_session)):
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body)
        if payload.get("type") != "PAYMENT_SUCCESS_WEBHOOK":
            return {"detail": "Ignored."}
        order_id = payload["data"]["order"]["order_id"]
        if not isinstance(order_id, str) or not re.fullmatch(r"fee_[0-9a-f]{32}", order_id):
            return {"detail": "Ignored."}
    except (AttributeError, KeyError, TypeError, ValueError):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Invalid webhook body.") from None

    checkout = (await db.execute(select(FeeCheckout).where(FeeCheckout.id == uuid.UUID(order_id[4:])))).scalar_one_or_none()
    if checkout is None:
        return {"detail": "Ignored."}
    invoice = (await db.execute(select(FeeInvoice).where(FeeInvoice.id == checkout.invoice_id))).scalar_one()
    account = merchant_account(invoice.school_id)
    if account is None:
        raise ApiError(status.HTTP_502_BAD_GATEWAY, "Could not verify with the payment provider. Please check the payment status again shortly.")

    timestamp = request.headers.get("x-webhook-timestamp")
    signature = request.headers.get("x-webhook-signature")
    if not timestamp or not signature or not verify_cashfree_webhook(raw_body, timestamp, signature, secret_key=account["secret_key"]):
        raise ApiError(status.HTTP_403_FORBIDDEN, "Invalid webhook signature.")

    result = await _payment_status(db, checkout, account, None)
    await db.commit()
    if result["status"] != "paid":
        raise ApiError(status.HTTP_502_BAD_GATEWAY, "Could not verify with the payment provider. Please check the payment status again shortly.")
    return {"detail": "Payment verified."}


@checkout_router.post("/fee-checkouts/phonepe-webhook/")
async def fee_phonepe_webhook(request: Request, db: AsyncSession = Depends(get_db_session)):
    """School ke apne PhonePe merchant ka webhook (Authorization = SHA256(username:password) us account ka)."""
    from app.core import phonepe

    try:
        payload = json.loads(await request.body())
        order_id = (payload.get("payload") or {}).get("merchantOrderId")
        if not isinstance(order_id, str) or not re.fullmatch(r"fee_[0-9a-f]{32}", order_id):
            return {"detail": "Ignored."}
    except (AttributeError, TypeError, ValueError):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Invalid webhook body.") from None
    checkout = (await db.execute(select(FeeCheckout).where(FeeCheckout.id == uuid.UUID(order_id[4:])))).scalar_one_or_none()
    if checkout is None:
        return {"detail": "Ignored."}
    invoice = (await db.execute(select(FeeInvoice).where(FeeInvoice.id == checkout.invoice_id))).scalar_one()
    account = merchant_account(invoice.school_id)
    if account is None or account.get("provider") != "phonepe":
        raise ApiError(status.HTTP_502_BAD_GATEWAY, "Could not verify with the payment provider. Please check the payment status again shortly.")
    if not phonepe.verify_webhook(request.headers.get("authorization", ""), account=account):
        raise ApiError(status.HTTP_403_FORBIDDEN, "Invalid webhook signature.")
    result = await _payment_status(db, checkout, account, None)
    await db.commit()
    return {"detail": "Payment verified." if result["status"] == "paid" else "Recorded."}


# ---------- FeePayment actions: record-adjustment / collection / collection-csv ----------

@checkout_router.post("/fee-payments/{payment_id}/record-adjustment/", response_model=RecordAdjustmentOut)
async def record_payment_adjustment(
    request: Request,
    payment_id: uuid.UUID,
    body: dict,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """FeePaymentViewSet.action_roles only lists create/collection/collection_csv
    — record_adjustment falls through to write_roles = ADMIN_ONLY in Django,
    not FEE_STAFF (accountants can create payments but not record refunds)."""
    check_roles(current, ADMIN_ONLY)
    stmt = select(FeePayment).where(FeePayment.id == payment_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(FeePayment.school_id == current.user.school_id)
    payment = (await db.execute(stmt)).scalar_one_or_none()
    if payment is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    checkout = (await db.execute(select(FeeCheckout).where(FeeCheckout.payment_id == payment.id))).scalar_one_or_none()
    if checkout:
        refund_in = CashfreeRefundIn(**body)
        refund_data = await verify_cashfree_refund(payment, checkout, refund_in.refund_id)
        data = {"reason": refund_in.reason, **refund_data}
    else:
        offline_in = OfflineAdjustmentIn(**body)
        data = offline_in.model_dump()

    entry, created = await record_adjustment(db, payment, request, recorded_by_id=current.user.id, **data)
    await db.commit()
    return RecordAdjustmentOut(id=entry.id, recorded=created)


@checkout_router.get("/fee-payments/collection/")
async def fee_payment_collection(
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, FEE_READERS)
    stmt = await _payment_base_stmt(current, db)
    payment_ids = (await db.execute(stmt.with_only_columns(FeePayment.id))).scalars().all()

    today = date.today()
    month_start = today.replace(day=1)

    async def net_since(start: date) -> Decimal:
        received = await db.scalar(select(func.coalesce(func.sum(FeePayment.amount), 0)).where(FeePayment.id.in_(payment_ids), FeePayment.paid_on.between(start, today))) or Decimal("0")
        reversed_amount = await db.scalar(
            select(func.coalesce(func.sum(FeeAdjustment.amount), 0)).where(FeeAdjustment.payment_id.in_(payment_ids), FeeAdjustment.effective_date.between(start, today))
        ) or Decimal("0")
        return received - reversed_amount

    return {"today": await net_since(today), "this_month": await net_since(month_start)}


@checkout_router.get("/fee-payments/collection-csv/")
async def fee_payment_collection_csv(
    start: date,
    end: date,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, FEE_STAFF)
    dates = CollectionDatesIn(start=start, end=end)
    stmt = await _payment_base_stmt(current, db)
    payment_ids = (await db.execute(stmt.with_only_columns(FeePayment.id))).scalars().all()
    return await export_collection(db, payment_ids, dates.start, dates.end)


@checkout_router.get("/fee-invoices/pending-csv/")
async def fee_invoice_pending_csv(
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, FEE_STAFF)
    stmt = await _invoice_base_stmt(current, db)
    invoices = (await db.execute(stmt)).scalars().all()
    rows = await _invoices_out_bulk(db, invoices)
    school_ids = list({invoice.school_id for invoice in invoices})
    schools_by_id: dict[uuid.UUID, str] = {}
    if school_ids:
        school_rows = (await db.execute(select(School.id, School.name).where(School.id.in_(school_ids)))).all()
        schools_by_id = {school_id: name for school_id, name in school_rows}
    rows_data = []
    for invoice, row in zip(invoices, rows):
        if row["balance"] <= 0:
            continue
        rows_data.append((
            schools_by_id.get(invoice.school_id, ""), row["class_level"], row["admission_no"], row["student_name"], invoice.invoice_no,
            invoice.title, invoice.due_date.isoformat(), str(row["total"]), str(row["paid"]), str(row["balance"]),
        ))
    rows_data.sort(key=lambda r: (r[0], r[1], r[2]))

    return csv_download(
        "pending-school-fees.csv",
        ["School", "Class", "Admission no.", "Student", "Invoice", "Fee", "Due date", "Billed (INR)", "Net paid (INR)", "Balance (INR)"],
        rows_data,
    )
