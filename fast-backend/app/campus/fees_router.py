"""Port of apps/campus/views.py's Fee* viewsets — core CRUD + financial
calculations only. The refund-adjustment/collection/collection-csv/pending-csv
actions live in fee_checkout_router.py (registered first in main.py, so their
routes take precedence — keep those actions there, not here, to avoid route
collisions)."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.campus.models import FeeAdjustment, FeeCheckout, FeeInvoice, FeePayment, FeeStructure
from app.campus.schemas import (
    FeeInvoiceCreate,
    FeeInvoiceOut,
    FeeInvoiceSummaryOut,
    FeeInvoiceUpdate,
    FeePaymentCreate,
    FeePaymentOut,
    FeeStructureCreate,
    FeeStructureOut,
    FeeStructureUpdate,
    GenerateInvoicesOut,
)
from app.core.audit import log_action
from app.core.crud_base import check_roles, resolve_school_id
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.pagination import Page, PageParams, paginate
from app.core.roles import ADMIN_ONLY, FEE_STAFF, Role
from app.core.student_parent_alerts import notify_student_parent_group
from app.schools.models import School
from app.students.models import ParentStudentLink, Student

FEE_READERS = [*FEE_STAFF, Role.STUDENT, Role.PARENT]

structure_router = APIRouter(prefix="/fee-structures", tags=["fees"])
invoice_router = APIRouter(prefix="/fee-invoices", tags=["fees"])
payment_router = APIRouter(prefix="/fee-payments", tags=["fees"])


def _invoice_balance_exprs():
    """Matches with_fee_invoice_totals()'s paid/total subqueries — one bounded
    pair of correlated scalar subqueries, not a per-row Python loop."""
    paid_sq = (
        select(func.coalesce(func.sum(FeePayment.amount), 0))
        .where(FeePayment.invoice_id == FeeInvoice.id)
        .scalar_subquery()
    )
    adjusted_sq = (
        select(func.coalesce(func.sum(FeeAdjustment.amount), 0))
        .select_from(FeeAdjustment)
        .join(FeePayment, FeePayment.id == FeeAdjustment.payment_id)
        .where(FeePayment.invoice_id == FeeInvoice.id)
        .scalar_subquery()
    )
    pending_checkout_sq = (
        select(FeeCheckout.id)
        .where(FeeCheckout.invoice_id == FeeInvoice.id, FeeCheckout.closed.is_(False))
        .limit(1)
        .scalar_subquery()
    )
    return paid_sq, adjusted_sq, pending_checkout_sq


async def _invoices_out_bulk(db: AsyncSession, invoices: list[FeeInvoice]) -> list[dict]:
    if not invoices:
        return []
    invoice_ids = [invoice.id for invoice in invoices]
    student_ids = list({invoice.student_id for invoice in invoices if invoice.student_id})

    paid_rows = (await db.execute(
        select(FeePayment.invoice_id, func.coalesce(func.sum(FeePayment.amount), 0))
        .where(FeePayment.invoice_id.in_(invoice_ids))
        .group_by(FeePayment.invoice_id)
    )).all()
    paid_by_invoice = {invoice_id: Decimal(str(amount)) for invoice_id, amount in paid_rows}

    adj_rows = (await db.execute(
        select(FeePayment.invoice_id, func.coalesce(func.sum(FeeAdjustment.amount), 0))
        .select_from(FeeAdjustment)
        .join(FeePayment, FeePayment.id == FeeAdjustment.payment_id)
        .where(FeePayment.invoice_id.in_(invoice_ids))
        .group_by(FeePayment.invoice_id)
    )).all()
    adj_by_invoice = {invoice_id: Decimal(str(amount)) for invoice_id, amount in adj_rows}

    pending_rows = (await db.execute(
        select(FeeCheckout.invoice_id, FeeCheckout.id)
        .where(FeeCheckout.invoice_id.in_(invoice_ids), FeeCheckout.closed.is_(False))
    )).all()
    pending_by_invoice: dict[uuid.UUID, uuid.UUID] = {}
    for invoice_id, checkout_id in pending_rows:
        pending_by_invoice.setdefault(invoice_id, checkout_id)

    students_by_id: dict[uuid.UUID, tuple[str, str, str]] = {}
    if student_ids:
        student_rows = (await db.execute(
            select(Student, User).join(User, User.id == Student.user_id).where(Student.id.in_(student_ids))
        )).all()
        for student, user in student_rows:
            name = f"{user.first_name} {user.last_name}".strip() or user.email
            students_by_id[student.id] = (name, student.admission_no, student.class_level)

    today = date.today()
    out: list[dict] = []
    for invoice in invoices:
        received = paid_by_invoice.get(invoice.id, Decimal("0"))
        adjusted = adj_by_invoice.get(invoice.id, Decimal("0"))
        paid = received - adjusted
        total = invoice.amount - invoice.discount + invoice.fine
        balance = total - paid
        if paid >= total:
            invoice_status = "paid"
        elif paid > 0:
            invoice_status = "partial"
        elif invoice.due_date < today:
            invoice_status = "overdue"
        else:
            invoice_status = "unpaid"
        student_name, admission_no, class_level = students_by_id.get(invoice.student_id, ("", "", ""))
        out.append({
            "id": invoice.id, "school_id": invoice.school_id, "student_id": invoice.student_id,
            "student_name": student_name, "admission_no": admission_no, "class_level": class_level,
            "fee_structure_id": invoice.fee_structure_id, "invoice_no": invoice.invoice_no, "title": invoice.title,
            "amount": invoice.amount, "discount": invoice.discount, "fine": invoice.fine, "due_date": invoice.due_date,
            "notes": invoice.notes, "total": total, "paid": paid, "balance": balance, "status": invoice_status,
            "pending_checkout_id": pending_by_invoice.get(invoice.id), "created_at": invoice.created_at, "updated_at": invoice.updated_at,
        })
    return out


async def _invoice_out(db: AsyncSession, invoice: FeeInvoice) -> dict:
    return (await _invoices_out_bulk(db, [invoice]))[0]


def _new_invoice_no() -> str:
    import secrets

    return "INV-" + secrets.token_hex(4).upper()


def _new_receipt_no() -> str:
    import secrets

    return "RCT-" + secrets.token_hex(4).upper()


# ================================================================== FeeStructure

@structure_router.get("/", response_model=Page[FeeStructureOut])
async def list_fee_structures(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, FEE_STAFF)
    stmt = select(FeeStructure)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(FeeStructure.school_id == current.user.school_id)
    page = await paginate(db, stmt.order_by(FeeStructure.due_date, FeeStructure.name), params, request)
    rows = []
    for structure in page["results"]:
        year_name = ""
        if structure.academic_year_id:
            from app.academics.models import AcademicYear

            year = (await db.execute(select(AcademicYear).where(AcademicYear.id == structure.academic_year_id))).scalar_one_or_none()
            year_name = year.name if year else ""
        invoice_count = await db.scalar(select(func.count()).where(FeeInvoice.fee_structure_id == structure.id))
        rows.append({**{c.name: getattr(structure, c.name) for c in FeeStructure.__table__.c}, "school": structure.school_id, "academic_year": structure.academic_year_id, "academic_year_name": year_name, "invoice_count": invoice_count or 0})
    page["results"] = rows
    return page


async def _get_structure_or_404(db: AsyncSession, current: AuthenticatedUser, structure_id: uuid.UUID) -> FeeStructure:
    stmt = select(FeeStructure).where(FeeStructure.id == structure_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(FeeStructure.school_id == current.user.school_id)
    structure = (await db.execute(stmt)).scalar_one_or_none()
    if structure is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return structure


@structure_router.get("/{structure_id}/", response_model=FeeStructureOut)
async def retrieve_fee_structure(
    structure_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, FEE_STAFF)
    structure = await _get_structure_or_404(db, current, structure_id)
    invoice_count = await db.scalar(select(func.count()).where(FeeInvoice.fee_structure_id == structure.id))
    return {**{c.name: getattr(structure, c.name) for c in FeeStructure.__table__.c}, "school": structure.school_id, "academic_year": structure.academic_year_id, "academic_year_name": "", "invoice_count": invoice_count or 0}


@structure_router.post("/", response_model=FeeStructureOut, status_code=status.HTTP_201_CREATED)
async def create_fee_structure(
    request: Request,
    body: FeeStructureCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    school_id = await resolve_school_id(current, db, body.school)
    structure = FeeStructure(id=uuid.uuid4(), school_id=school_id, **body.model_dump(exclude={"school"}))
    db.add(structure)
    await db.flush()
    await log_action(db, request, "create", user_id=current.user.id, model_name="FeeStructure", object_id=structure.id, school_id=school_id)
    return {**{c.name: getattr(structure, c.name) for c in FeeStructure.__table__.c}, "school": structure.school_id, "academic_year": structure.academic_year_id, "academic_year_name": "", "invoice_count": 0}


@structure_router.patch("/{structure_id}/", response_model=FeeStructureOut)
async def update_fee_structure(
    request: Request,
    structure_id: uuid.UUID,
    body: FeeStructureUpdate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    structure = await _get_structure_or_404(db, current, structure_id)
    data = body.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(structure, field, value)
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="FeeStructure", object_id=structure.id, school_id=structure.school_id, changes={"fields": sorted(data.keys())})
    invoice_count = await db.scalar(select(func.count()).where(FeeInvoice.fee_structure_id == structure.id))
    return {**{c.name: getattr(structure, c.name) for c in FeeStructure.__table__.c}, "school": structure.school_id, "academic_year": structure.academic_year_id, "academic_year_name": "", "invoice_count": invoice_count or 0}


@structure_router.delete("/{structure_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_fee_structure(
    request: Request,
    structure_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    structure = await _get_structure_or_404(db, current, structure_id)
    object_id, school_id = structure.id, structure.school_id
    await db.delete(structure)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This record is linked to records that must be retained.") from None
    await log_action(db, request, "delete", user_id=current.user.id, model_name="FeeStructure", object_id=object_id, school_id=school_id)


@structure_router.post("/{structure_id}/generate-invoices/", response_model=GenerateInvoicesOut)
async def generate_invoices(
    request: Request,
    structure_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    structure = (await db.execute(select(FeeStructure).where(FeeStructure.id == structure_id).with_for_update())).scalar_one_or_none()
    if structure is None or (current.user.role != Role.SUPER_ADMIN.value and structure.school_id != current.user.school_id):
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if not structure.is_active:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Activate this fee before generating invoices.")

    students_stmt = select(Student.id).where(Student.school_id == structure.school_id, Student.is_active.is_(True))
    if structure.class_level:
        students_stmt = students_stmt.where(Student.class_level == structure.class_level)
    student_ids = (await db.execute(students_stmt)).scalars().all()
    existing_ids = set((await db.execute(select(FeeInvoice.student_id).where(FeeInvoice.fee_structure_id == structure.id, FeeInvoice.student_id.in_(student_ids)))).scalars().all())

    created = 0
    for student_id in student_ids:
        if student_id in existing_ids:
            continue
        db.add(FeeInvoice(
            id=uuid.uuid4(), school_id=structure.school_id, student_id=student_id, fee_structure_id=structure.id,
            invoice_no=_new_invoice_no(), title=structure.name, amount=structure.amount, discount=0, fine=0,
            due_date=structure.due_date, notes="",
        ))
        created += 1
    await db.flush()
    await log_action(db, request, "fee_invoices_generated", user_id=current.user.id, model_name="FeeStructure", object_id=structure.id, school_id=structure.school_id, changes={"created": created})
    await db.commit()
    return GenerateInvoicesOut(created=created, detail=f"{created} invoices created for {len(student_ids)} students.")


# ================================================================== FeeInvoice

def _parent_invoice_filter(prefix_student):
    """Matches apps/campus/fee_checkout_views.py's parent_invoices() — returns a
    correlated-subquery predicate restricting to invoices for the current
    parent's actively-linked, active students."""
    return Student.id.in_(
        select(ParentStudentLink.student_id)
        .join(Student, Student.id == ParentStudentLink.student_id)
        .join(User, User.id == Student.user_id)
        .where(
            ParentStudentLink.is_active.is_(True), Student.is_active.is_(True), User.is_active.is_(True),
        )
    )


async def _invoice_base_stmt(current: AuthenticatedUser, db: AsyncSession):
    stmt = select(FeeInvoice)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(FeeInvoice.school_id == current.user.school_id)
    if current.user.role == Role.STUDENT.value:
        student = (await db.execute(select(Student).where(Student.user_id == current.user.id))).scalar_one_or_none()
        return stmt.where(FeeInvoice.student_id == (student.id if student else None))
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
        return stmt.where(FeeInvoice.student_id.in_(active_ids))
    return stmt


@invoice_router.get("/", response_model=Page[FeeInvoiceOut])
async def list_fee_invoices(
    request: Request,
    status_filter: str | None = None,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, FEE_READERS)
    stmt = await _invoice_base_stmt(current, db)
    if status_filter in ("paid", "partial", "unpaid", "overdue"):
        received, adjusted, _ = _invoice_balance_exprs()
        paid = received - adjusted
        total = FeeInvoice.amount - FeeInvoice.discount + FeeInvoice.fine
        if status_filter == "paid":
            stmt = stmt.where(paid >= total)
        elif status_filter == "partial":
            stmt = stmt.where(paid > 0, paid < total)
        else:
            due = FeeInvoice.due_date < date.today()
            stmt = stmt.where(paid <= 0, paid < total, due if status_filter == "overdue" else ~due)
    page = await paginate(db, stmt.order_by(FeeInvoice.due_date.desc(), FeeInvoice.created_at.desc()), params, request)
    page["results"] = await _invoices_out_bulk(db, page["results"])
    return page


@invoice_router.get("/summary/", response_model=FeeInvoiceSummaryOut)
async def fee_invoice_summary(
    status_filter: str | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Registered BEFORE /{invoice_id}/ (literal path before parameterized) —
    same reasoning as elsewhere in this codebase: a path param segment matches
    any literal segment, so "summary" would otherwise fail UUID parsing against
    {invoice_id} -> 422 instead of reaching this handler."""
    check_roles(current, [*FEE_STAFF, Role.STUDENT])
    stmt = await _invoice_base_stmt(current, db)
    invoices = (await db.execute(stmt)).scalars().all()
    rows = await _invoices_out_bulk(db, invoices)
    if status_filter in ("paid", "partial", "unpaid", "overdue"):
        rows = [row for row in rows if row["status"] == status_filter]
    total = sum((row["total"] for row in rows), Decimal("0"))
    collected = sum((row["paid"] for row in rows), Decimal("0"))
    overdue = sum(1 for row in rows if row["status"] == "overdue")
    return FeeInvoiceSummaryOut(invoices=len(rows), total=total, collected=collected, due=total - collected, overdue=overdue)


async def _get_invoice_or_404(db: AsyncSession, current: AuthenticatedUser, invoice_id: uuid.UUID) -> FeeInvoice:
    stmt = (await _invoice_base_stmt(current, db)).where(FeeInvoice.id == invoice_id)
    invoice = (await db.execute(stmt)).scalar_one_or_none()
    if invoice is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return invoice


@invoice_router.get("/{invoice_id}/", response_model=FeeInvoiceOut)
async def retrieve_fee_invoice(
    invoice_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, FEE_READERS)
    invoice = await _get_invoice_or_404(db, current, invoice_id)
    return await _invoice_out(db, invoice)


@invoice_router.post("/", response_model=FeeInvoiceOut, status_code=status.HTTP_201_CREATED)
async def create_fee_invoice(
    request: Request,
    body: FeeInvoiceCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    school_id = await resolve_school_id(current, db, body.school)
    invoice = FeeInvoice(
        id=uuid.uuid4(), school_id=school_id, invoice_no=_new_invoice_no(), fee_structure_id=None,
        **body.model_dump(exclude={"school"}),
    )
    db.add(invoice)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A record with these details already exists.") from None

    balance = invoice.amount - invoice.discount + invoice.fine
    if balance > 0:
        await notify_student_parent_group(
            db, school_id=invoice.school_id, student_ids=[invoice.student_id], event_key=f"fee:{invoice.id}",
            kind="fee", title="New fee invoice",
            body=f"{invoice.invoice_no} · {invoice.title} is due {invoice.due_date:%d %b %Y}. Check the family portal for the current balance.",
            include_students=False,
        )
    await log_action(db, request, "create", user_id=current.user.id, model_name="FeeInvoice", object_id=invoice.id, school_id=school_id)
    return await _invoice_out(db, invoice)


@invoice_router.patch("/{invoice_id}/", response_model=FeeInvoiceOut)
async def update_fee_invoice(
    request: Request,
    invoice_id: uuid.UUID,
    body: FeeInvoiceUpdate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    stmt = select(FeeInvoice).where(FeeInvoice.id == invoice_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(FeeInvoice.school_id == current.user.school_id)
    invoice = (await db.execute(stmt.with_for_update())).scalar_one_or_none()
    if invoice is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if await db.scalar(select(FeeCheckout.id).where(FeeCheckout.invoice_id == invoice.id, FeeCheckout.closed.is_(False))):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "An online payment is open for this invoice. Check its status before changing the invoice or recording another payment.")

    data = body.model_dump(exclude_unset=True)
    financial_fields = {"student", "amount", "discount", "fine"}
    if financial_fields & set(data):
        has_online_payment = await db.scalar(
            select(FeeCheckout.id).where(FeeCheckout.invoice_id == invoice.id, FeeCheckout.payment_id.isnot(None))
        )
        if has_online_payment:
            raise ApiError(status.HTTP_400_BAD_REQUEST, "The student and amounts are fixed after an online payment has been recorded.")

    for field, value in data.items():
        setattr(invoice, field, value)
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="FeeInvoice", object_id=invoice.id, school_id=invoice.school_id, changes={"fields": sorted(data.keys())})
    return await _invoice_out(db, invoice)


@invoice_router.delete("/{invoice_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_fee_invoice(
    request: Request,
    invoice_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    stmt = select(FeeInvoice).where(FeeInvoice.id == invoice_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(FeeInvoice.school_id == current.user.school_id)
    invoice = (await db.execute(stmt.with_for_update())).scalar_one_or_none()
    if invoice is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if await db.scalar(select(FeeCheckout.id).where(FeeCheckout.invoice_id == invoice.id)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This invoice has an online payment history and cannot be deleted.")
    if await db.scalar(select(FeePayment.id).where(FeePayment.invoice_id == invoice.id)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This invoice has payments. Delete the payments first.")
    object_id, school_id = invoice.id, invoice.school_id
    await db.delete(invoice)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="FeeInvoice", object_id=object_id, school_id=school_id)


# ================================================================== FeePayment

async def _payment_base_stmt(current: AuthenticatedUser, db: AsyncSession):
    stmt = select(FeePayment)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(FeePayment.school_id == current.user.school_id)
    if current.user.role == Role.STUDENT.value:
        student = (await db.execute(select(Student).where(Student.user_id == current.user.id))).scalar_one_or_none()
        return stmt.where(FeePayment.invoice_id.in_(select(FeeInvoice.id).where(FeeInvoice.student_id == (student.id if student else None))))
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
        return stmt.where(FeePayment.invoice_id.in_(select(FeeInvoice.id).where(FeeInvoice.student_id.in_(active_ids))))
    return stmt


async def _payment_out(db: AsyncSession, payment: FeePayment) -> dict:
    invoice = (await db.execute(select(FeeInvoice).where(FeeInvoice.id == payment.invoice_id))).scalar_one_or_none()
    student_row = None
    if invoice:
        student_row = (await db.execute(
            select(Student, User).join(User, User.id == Student.user_id).where(Student.id == invoice.student_id)
        )).first()
    received_by_name = ""
    if payment.received_by_id:
        received_by = (await db.execute(select(User).where(User.id == payment.received_by_id))).scalar_one_or_none()
        received_by_name = (f"{received_by.first_name} {received_by.last_name}".strip() or received_by.email) if received_by else ""
    school = (await db.execute(select(School).where(School.id == payment.school_id))).scalar_one()
    adjustments = (await db.execute(select(FeeAdjustment).where(FeeAdjustment.payment_id == payment.id))).scalars().all()
    adjustment_total = sum((a.amount for a in adjustments), Decimal("0.00"))
    has_checkout = bool(await db.scalar(select(FeeCheckout.id).where(FeeCheckout.payment_id == payment.id)))

    kind_labels = {"cashfree_refund": "Cashfree refund", "offline_refund": "Refund recorded by school", "correction": "Payment correction"}
    return {
        "id": payment.id, "school_id": payment.school_id, "invoice_id": payment.invoice_id,
        "invoice_no": invoice.invoice_no if invoice else "", "invoice_title": invoice.title if invoice else "",
        "student_name": (f"{student_row[1].first_name} {student_row[1].last_name}".strip() or student_row[1].email) if student_row else "",
        "admission_no": student_row[0].admission_no if student_row else "",
        "receipt_no": payment.receipt_no, "amount": payment.amount, "paid_on": payment.paid_on, "mode": payment.mode,
        "reference": payment.reference, "received_by_id": payment.received_by_id, "received_by_name": received_by_name,
        "school_details": {"name": school.name, "address": school.address, "city": school.city, "state": school.state, "pincode": school.pincode, "phone": school.phone},
        "adjustments": [{"id": a.id, "label": kind_labels.get(a.kind, a.kind), "amount": a.amount, "effective_date": a.effective_date, "reference": a.reference} for a in adjustments],
        "adjustment_total": str(adjustment_total), "cashfree_payment": has_checkout,
        "created_at": payment.created_at, "updated_at": payment.updated_at,
    }


@payment_router.get("/", response_model=Page[FeePaymentOut])
async def list_fee_payments(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, FEE_READERS)
    stmt = await _payment_base_stmt(current, db)
    page = await paginate(db, stmt.order_by(FeePayment.paid_on.desc(), FeePayment.created_at.desc()), params, request)
    page["results"] = [await _payment_out(db, payment) for payment in page["results"]]
    return page


async def _get_payment_or_404(db: AsyncSession, current: AuthenticatedUser, payment_id: uuid.UUID) -> FeePayment:
    stmt = (await _payment_base_stmt(current, db)).where(FeePayment.id == payment_id)
    payment = (await db.execute(stmt)).scalar_one_or_none()
    if payment is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return payment


@payment_router.get("/{payment_id}/", response_model=FeePaymentOut)
async def retrieve_fee_payment(
    payment_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, FEE_READERS)
    payment = await _get_payment_or_404(db, current, payment_id)
    return await _payment_out(db, payment)


@payment_router.get("/{payment_id}/receipt-pdf/")
async def fee_payment_receipt_pdf(
    payment_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    from fastapi.responses import Response as RawResponse
    from app.campus.fee_receipt_layout import render_fee_receipt_pdf

    check_roles(current, FEE_READERS)
    payment = await _get_payment_or_404(db, current, payment_id)
    payment_data = await _payment_out(db, payment)
    invoice = (await db.execute(select(FeeInvoice).where(FeeInvoice.id == payment.invoice_id))).scalar_one_or_none()
    invoice_data = await _invoice_out(db, invoice) if invoice else {}
    school = payment_data["school_details"]
    pdf_bytes = render_fee_receipt_pdf({
        "receipt_no": payment_data["receipt_no"],
        "paid_on": payment_data["paid_on"].isoformat() if payment_data["paid_on"] else "-",
        "invoice_no": payment_data["invoice_no"],
        "invoice_title": payment_data["invoice_title"],
        "invoice_amount": invoice_data.get("amount", 0),
        "invoice_discount": invoice_data.get("discount", 0),
        "invoice_fine": invoice_data.get("fine", 0),
        "invoice_balance": invoice_data.get("balance", 0),
        "mode": payment_data["mode"],
        "reference": payment_data["reference"],
        "amount": payment_data["amount"],
        "adjustment_total": payment_data["adjustment_total"],
        "adjustments": payment_data["adjustments"],
        "student_name": payment_data["student_name"],
        "admission_no": payment_data["admission_no"],
        "class_level": invoice_data.get("class_level", ""),
        "received_by_name": payment_data["received_by_name"],
        "school_name": school["name"],
        "school_address": school["address"],
        "school_city": school["city"],
        "school_state": school["state"],
        "school_pincode": school["pincode"],
        "school_phone": school["phone"],
    })
    return RawResponse(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="Fee-Receipt-{payment.receipt_no}.pdf"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@payment_router.post("/", response_model=FeePaymentOut, status_code=status.HTTP_201_CREATED)
async def create_fee_payment(
    request: Request,
    body: FeePaymentCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, FEE_STAFF)
    school_id = await resolve_school_id(current, db, body.school)
    invoice = (await db.execute(select(FeeInvoice).where(FeeInvoice.id == body.invoice, FeeInvoice.school_id == school_id).with_for_update())).scalar_one_or_none()
    if invoice is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"invoice": ["A valid choice for this school is required."]})
    if await db.scalar(select(FeeCheckout.id).where(FeeCheckout.invoice_id == invoice.id, FeeCheckout.closed.is_(False))):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "An online payment is open for this invoice. Check its status before changing the invoice or recording another payment.")

    invoice_row = await _invoice_out(db, invoice)
    balance = invoice_row["balance"]
    if body.amount > balance:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"amount": [f"Amount is more than the balance due ({balance})."]})

    payment = FeePayment(
        id=uuid.uuid4(), school_id=school_id, invoice_id=body.invoice, receipt_no=_new_receipt_no(),
        amount=body.amount, paid_on=body.paid_on, mode=body.mode, reference=body.reference, received_by_id=current.user.id,
    )
    db.add(payment)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A record with these details already exists.") from None
    await log_action(db, request, "create", user_id=current.user.id, model_name="FeePayment", object_id=payment.id, school_id=school_id)
    return await _payment_out(db, payment)


@payment_router.delete("/{payment_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_fee_payment(
    request: Request,
    payment_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    payment = await _get_payment_or_404(db, current, payment_id)
    invoice = (await db.execute(select(FeeInvoice).where(FeeInvoice.id == payment.invoice_id).with_for_update())).scalar_one_or_none()
    if invoice and await db.scalar(select(FeeCheckout.id).where(FeeCheckout.invoice_id == invoice.id, FeeCheckout.closed.is_(False))):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "An online payment is open for this invoice. Check its status before changing the invoice or recording another payment.")
    if await db.scalar(select(FeeCheckout.id).where(FeeCheckout.payment_id == payment.id)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Verified online payments cannot be deleted.")
    if await db.scalar(select(FeeAdjustment.id).where(FeeAdjustment.payment_id == payment.id)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A receipt with an adjustment cannot be deleted.")
    object_id, school_id = payment.id, payment.school_id
    await db.delete(payment)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="FeePayment", object_id=object_id, school_id=school_id)


